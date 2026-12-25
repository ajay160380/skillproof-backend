from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from operations.models import Organization, Department, OperationTask

User = get_user_model()

class SecurityPrivilegeEscalationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user(
            username="candidate1",
            email="candidate1@example.com",
            password="Password123!",
            role="candidate"
        )
        self.admin_user = User.objects.create_user(
            username="admin1",
            email="admin1@example.com",
            password="Password123!",
            role="admin",
            is_staff=True
        )
        self.superadmin_user = User.objects.create_user(
            username="super1",
            email="super1@example.com",
            password="Password123!",
            role="superadmin",
            is_superuser=True
        )

    def test_cannot_register_with_superadmin_role(self):
        payload = {
            "username": "hacker1",
            "email": "hacker1@example.com",
            "password": "Password123!",
            "role": "superadmin"
        }
        res = self.client.post("/api/auth/register/", payload)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="hacker1").exists())

    def test_patch_me_cannot_change_role_or_privileges(self):
        self.client.force_authenticate(user=self.candidate)
        res = self.client.patch("/api/auth/me/", {
            "role": "admin",
            "is_staff": True,
            "is_superuser": True,
            "is_verified": True
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.role, "candidate")
        self.assertFalse(self.candidate.is_staff)
        self.assertFalse(self.candidate.is_superuser)
        self.assertFalse(self.candidate.is_verified)

    def test_non_admin_cannot_access_operations_users(self):
        self.client.force_authenticate(user=self.candidate)
        res = self.client.get("/api/operations/users/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_public_profile_does_not_leak_email(self):
        res = self.client.get(f"/api/auth/profile/{self.candidate.username}/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["username"], self.candidate.username)
        self.assertNotIn("email", res.data)

    def test_public_profile_lookup_strictly_by_username(self):
        # Numeric ID lookup should fail
        res = self.client.get(f"/api/auth/profile/{self.candidate.id}/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        # Email lookup should fail
        res = self.client.get(f"/api/auth/profile/{self.candidate.email}/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_register_normalizes_email_case_insensitively(self):
        payload1 = {
            "username": "usercase1",
            "email": "CaseUser@Example.COM",
            "password": "Password123!",
            "role": "candidate"
        }
        res1 = self.client.post("/api/auth/register/", payload1)
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res1.data["user"]["email"], "caseuser@example.com")

        # Duplicate check with different case
        payload2 = {
            "username": "usercase2",
            "email": "caseuser@example.com",
            "password": "Password123!",
            "role": "candidate"
        }
        res2 = self.client.post("/api/auth/register/", payload2)
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_blacklists_refresh_token(self):
        login_res = self.client.post("/api/auth/login/", {
            "email": self.candidate.email,
            "password": "Password123!"
        })
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        refresh = login_res.data["refresh"]
        access = login_res.data["access"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_res = self.client.post("/api/auth/logout/", {"refresh": refresh})
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)

        # Refreshing blacklisted token should fail
        refresh_res = self.client.post("/api/auth/refresh/", {"refresh": refresh})
        self.assertEqual(refresh_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_change_role_permissions_and_restrictions(self):
        # Non-admin cannot call change-role
        self.client.force_authenticate(user=self.candidate)
        res = self.client.post(f"/api/operations/users/{self.candidate.id}/change-role/", {"role": "admin"})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # Admin cannot change own role
        self.client.force_authenticate(user=self.admin_user)
        res = self.client.post(f"/api/operations/users/{self.admin_user.id}/change-role/", {"role": "superadmin"})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Admin cannot grant superadmin
        res = self.client.post(f"/api/operations/users/{self.candidate.id}/change-role/", {"role": "superadmin"})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # Superadmin CAN grant superadmin
        self.client.force_authenticate(user=self.superadmin_user)
        res = self.client.post(f"/api/operations/users/{self.candidate.id}/change-role/", {"role": "superadmin"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.role, "superadmin")

    def test_operations_task_permission_enforcement(self):
        org = Organization.objects.create(name="Test Org", code="TORG")
        dept = Department.objects.create(organization=org, name="Eng", code="ENG")
        task = OperationTask.objects.create(
            organization=org,
            department=dept,
            title="Clean Database",
            assigned_to=self.candidate,
            created_by=self.admin_user,
            mis_score=0
        )

        # Normal candidate cannot delete or update tasks
        self.client.force_authenticate(user=self.candidate)
        res_del = self.client.delete(f"/api/operations/tasks/{task.id}/")
        self.assertEqual(res_del.status_code, status.HTTP_403_FORBIDDEN)

        res_patch = self.client.patch(f"/api/operations/tasks/{task.id}/", {"mis_score": 100})
        self.assertEqual(res_patch.status_code, status.HTTP_403_FORBIDDEN)

        # Normal candidate CAN submit proof for their assigned task
        res_proof = self.client.post(f"/api/operations/tasks/{task.id}/submit-proof/", {
            "proof_submission": "Database cleaned."
        })
        self.assertEqual(res_proof.status_code, status.HTTP_200_OK)
        task.refresh_from_db()
        self.assertEqual(task.status, "completed")

    def test_audit_privileged_users_management_command(self):
        from io import StringIO
        from django.core.management import call_command

        # Create a non-staff user with admin role (simulating old bug)
        sneaky_admin = User.objects.create(
            username="sneaky_admin",
            email="sneaky@example.com",
            role="admin",
            is_staff=False,
            is_superuser=False
        )

        out = StringIO()
        call_command("audit_privileged_users", stdout=out)
        output = out.getvalue()
        self.assertIn("sneaky_admin", output)
        self.assertIn("Found 1 non-staff user(s)", output)

        # Test with demote
        out_demote = StringIO()
        call_command("audit_privileged_users", "--demote", stdout=out_demote)
        sneaky_admin.refresh_from_db()
        self.assertEqual(sneaky_admin.role, "candidate")


class OAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_oauth_config_disabled_when_keys_missing(self):
        from django.test import override_settings
        with override_settings(
            GOOGLE_OAUTH_CLIENT_ID="",
            GOOGLE_OAUTH_CLIENT_SECRET="",
            GITHUB_OAUTH_CLIENT_ID="",
            GITHUB_OAUTH_CLIENT_SECRET="",
        ):
            res = self.client.get("/api/auth/oauth/config/")
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertFalse(res.data["google"]["enabled"])
            self.assertFalse(res.data["github"]["enabled"])

    def test_oauth_unconfigured_returns_503(self):
        from django.test import override_settings
        from rest_framework.test import APIRequestFactory
        from accounts.views import GoogleOAuthView

        factory = APIRequestFactory()
        request = factory.post("/api/auth/oauth/google/", {
            "code": "abc",
            "redirect_uri": "http://localhost:5173/auth/callback/google",
        }, format="json")
        with override_settings(GOOGLE_OAUTH_CLIENT_ID="", GOOGLE_OAUTH_CLIENT_SECRET=""):
            res = GoogleOAuthView.as_view()(request)
            self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    def test_google_oauth_returns_onboarding_for_new_user_and_completes_safely(self):
        from unittest.mock import patch, MagicMock
        from django.test import override_settings

        mock_token = MagicMock(status_code=200)
        mock_token.json.return_value = {"access_token": "google-tok"}
        mock_profile = MagicMock(status_code=200)
        mock_profile.json.return_value = {
            "email": "NewOAuth@Example.COM",
            "email_verified": True,
            "name": "OAuth User",
        }

        with override_settings(
            GOOGLE_OAUTH_CLIENT_ID="gid",
            GOOGLE_OAUTH_CLIENT_SECRET="gsec",
            FRONTEND_URL="http://localhost:5173",
        ), patch("accounts.oauth.requests.post", return_value=mock_token), \
             patch("accounts.oauth.requests.get", return_value=mock_profile):
            res = self.client.post("/api/auth/oauth/google/", {
                "code": "valid-code",
                "redirect_uri": "http://localhost:5173/auth/callback/google",
            })

        # Should NOT create user silently — must return onboarding token first
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["needs_onboarding"])
        self.assertIn("onboarding_token", res.data)
        self.assertFalse(User.objects.filter(email="newoauth@example.com").exists())

        token = res.data["onboarding_token"]

        # Attacker tries to escalate role to superadmin during onboarding
        res_bad_role = self.client.post("/api/auth/oauth/complete/", {
            "onboarding_token": token,
            "role": "superadmin",
            "username": "newoauth_user",
        })
        self.assertEqual(res_bad_role.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid onboarding creates account with chosen role and optional GitHub link
        res_done = self.client.post("/api/auth/oauth/complete/", {
            "onboarding_token": token,
            "role": "recruiter",
            "username": "newoauth_user",
            "full_name": "OAuth Recruiter",
            "github_url": "github.com/newoauth",
            "company_name": "Acme Labs",
        })
        self.assertEqual(res_done.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", res_done.data)
        self.assertIn("refresh", res_done.data)
        user = User.objects.get(email="newoauth@example.com")
        self.assertEqual(user.role, "recruiter")
        self.assertEqual(user.github_url, "https://github.com/newoauth")
        self.assertFalse(user.has_usable_password())

    def test_github_oauth_rejects_unverified_email(self):
        from unittest.mock import patch, MagicMock
        from django.test import override_settings

        mock_token = MagicMock(status_code=200)
        mock_token.json.return_value = {"access_token": "gh-tok"}
        mock_profile = MagicMock(status_code=200)
        mock_profile.json.return_value = {"login": "octocat", "name": "Octo", "html_url": "https://github.com/octocat"}
        mock_emails = MagicMock(status_code=200)
        mock_emails.json.return_value = [{"email": "unverified@example.com", "primary": True, "verified": False}]

        with override_settings(
            GITHUB_OAUTH_CLIENT_ID="ghid",
            GITHUB_OAUTH_CLIENT_SECRET="ghsec",
            FRONTEND_URL="http://localhost:5173",
        ), patch("accounts.oauth.requests.post", return_value=mock_token), \
             patch("accounts.oauth.requests.get", side_effect=[mock_profile, mock_emails]):
            res = self.client.post("/api/auth/oauth/github/", {
                "code": "gh-code",
                "redirect_uri": "http://localhost:5173/auth/callback/github",
            })

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="unverified@example.com").exists())

    def test_github_oauth_preserves_existing_user_role(self):
        from unittest.mock import patch, MagicMock
        from django.test import override_settings

        existing = User.objects.create_user(
            username="recruiter_gh",
            email="recruiter_gh@example.com",
            password="Password123!",
            role="recruiter",
        )

        mock_token = MagicMock(status_code=200)
        mock_token.json.return_value = {"access_token": "gh-tok"}
        mock_profile = MagicMock(status_code=200)
        mock_profile.json.return_value = {"login": "recgh", "name": "Recruiter", "html_url": "https://github.com/recgh"}
        mock_emails = MagicMock(status_code=200)
        mock_emails.json.return_value = [{"email": "recruiter_gh@example.com", "primary": True, "verified": True}]

        with override_settings(
            GITHUB_OAUTH_CLIENT_ID="ghid",
            GITHUB_OAUTH_CLIENT_SECRET="ghsec",
            FRONTEND_URL="http://localhost:5173",
        ), patch("accounts.oauth.requests.post", return_value=mock_token), \
             patch("accounts.oauth.requests.get", side_effect=[mock_profile, mock_emails]):
            res = self.client.post("/api/auth/oauth/github/", {
                "code": "gh-code",
                "redirect_uri": "http://localhost:5173/auth/callback/github",
            })

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data["created"])
        existing.refresh_from_db()
        self.assertEqual(existing.role, "recruiter")
        self.assertEqual(existing.github_url, "https://github.com/recgh")


class DeleteAccountTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="todelete",
            email="delete@example.com",
            password="StrongPassword123!",
            role="candidate",
        )

    def test_requires_authentication(self):
        res1 = self.client.post("/api/auth/delete-account/send-otp/")
        self.assertEqual(res1.status_code, status.HTTP_401_UNAUTHORIZED)
        res2 = self.client.delete("/api/auth/delete-account/", {"confirmation": "DELETE", "otp": "123456"}, format="json")
        self.assertEqual(res2.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_send_otp_sends_email_when_smtp_configured(self):
        from django.test import override_settings
        from unittest.mock import patch

        self.client.force_authenticate(user=self.user)
        with override_settings(
            EMAIL_HOST="smtp.gmail.com",
            EMAIL_HOST_USER="sender@example.com",
            EMAIL_HOST_PASSWORD="app-password",
            DEBUG=False,
        ), patch("django.core.mail.send_mail") as mock_send:
            res = self.client.post("/api/auth/delete-account/send-otp/")
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertTrue(res.data["email_configured"])
            self.assertNotIn("debug_otp", res.data)
            mock_send.assert_called_once()

    def test_send_otp_prod_returns_503_when_smtp_missing(self):
        from django.test import override_settings
        from unittest.mock import patch

        self.client.force_authenticate(user=self.user)
        with override_settings(EMAIL_HOST="", EMAIL_HOST_USER="", DEBUG=False), \
             patch("django.utils.log.AdminEmailHandler.emit"):
            res = self.client.post("/api/auth/delete-account/send-otp/")
            self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    def test_rejects_wrong_otp_and_wrong_confirmation(self):
        from django.test import override_settings

        self.client.force_authenticate(user=self.user)
        with override_settings(EMAIL_HOST="", EMAIL_HOST_USER="", DEBUG=True):
            otp_res = self.client.post("/api/auth/delete-account/send-otp/")
        self.assertEqual(otp_res.status_code, status.HTTP_200_OK)
        real_otp = otp_res.data["debug_otp"]

        bad_conf = self.client.delete(
            "/api/auth/delete-account/",
            {"confirmation": "NOPE", "otp": real_otp},
            format="json",
        )
        self.assertEqual(bad_conf.status_code, status.HTTP_400_BAD_REQUEST)

        bad_otp = self.client.delete(
            "/api/auth/delete-account/",
            {"confirmation": "DELETE", "otp": "000000" if real_otp != "000000" else "111111"},
            format="json",
        )
        self.assertEqual(bad_otp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(User.objects.filter(id=self.user.id).exists())

    def test_deletes_account_with_valid_otp(self):
        from django.test import override_settings

        self.client.force_authenticate(user=self.user)
        with override_settings(EMAIL_HOST="", EMAIL_HOST_USER="", DEBUG=True):
            otp_res = self.client.post("/api/auth/delete-account/send-otp/")
        self.assertEqual(otp_res.status_code, status.HTTP_200_OK)
        real_otp = otp_res.data["debug_otp"]

        ok_res = self.client.delete(
            "/api/auth/delete-account/",
            {"confirmation": "DELETE", "otp": real_otp},
            format="json",
        )
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        self.assertFalse(User.objects.filter(id=self.user.id).exists())

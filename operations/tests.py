from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from operations.models import Organization, Department, OperationTask

User = get_user_model()


class OperationsAuthorizationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user(
            username="ops_cand", email="ops_cand@example.com", password="Password123!", role="candidate"
        )
        self.admin = User.objects.create_user(
            username="ops_admin", email="ops_admin@example.com", password="Password123!", role="admin", is_staff=True
        )
        self.superadmin = User.objects.create_user(
            username="ops_super", email="ops_super@example.com", password="Password123!", role="superadmin", is_staff=True, is_superuser=True
        )
        self.org = Organization.objects.create(name="SkillProof Org", code="SP-OPS-1")
        self.dept = Department.objects.create(name="Engineering", code="ENG-1", organization=self.org)
        self.task = OperationTask.objects.create(
            title="Audit Check",
            description="Verify proof",
            organization=self.org,
            department=self.dept,
            assigned_to=self.candidate,
            created_by=self.admin,
        )

    def test_candidate_cannot_access_admin_users_or_stats(self):
        self.client.force_authenticate(user=self.candidate)
        self.assertEqual(self.client.get("/api/operations/users/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get("/api/operations/dashboard/").status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_grant_superadmin_or_change_own_role(self):
        self.client.force_authenticate(user=self.admin)
        # Cannot promote to superadmin
        res = self.client.post(f"/api/operations/users/{self.candidate.id}/change-role/", {"role": "superadmin"})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        # Cannot change own role
        res_self = self.client.post(f"/api/operations/users/{self.admin.id}/change-role/", {"role": "recruiter"})
        self.assertEqual(res_self.status_code, status.HTTP_400_BAD_REQUEST)

    def test_superadmin_can_change_role(self):
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f"/api/operations/users/{self.candidate.id}/change-role/", {"role": "manager"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.role, "manager")

    def test_audit_task_validates_action_and_mis_score(self):
        self.client.force_authenticate(user=self.admin)
        res_bad_action = self.client.post(
            f"/api/operations/tasks/{self.task.id}/audit/",
            {"action": "invalid", "mis_score": 80},
        )
        self.assertEqual(res_bad_action.status_code, status.HTTP_400_BAD_REQUEST)

        res_bad_score = self.client.post(
            f"/api/operations/tasks/{self.task.id}/audit/",
            {"action": "approve", "mis_score": 150},
        )
        self.assertEqual(res_bad_score.status_code, status.HTTP_400_BAD_REQUEST)

        res_ok = self.client.post(
            f"/api/operations/tasks/{self.task.id}/audit/",
            {"action": "approve", "mis_score": 92},
        )
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "audited")

    def test_admin_ban_unban_blocks_login(self):
        self.client.force_authenticate(user=self.admin)

        # Cannot ban self
        res_self = self.client.post(f"/api/operations/users/{self.admin.id}/ban/", {"reason": "test"})
        self.assertEqual(res_self.status_code, status.HTTP_400_BAD_REQUEST)

        # Ban candidate
        res_ban = self.client.post(
            f"/api/operations/users/{self.candidate.id}/ban/",
            {"reason": "Multiple faces detected during test"},
        )
        self.assertEqual(res_ban.status_code, status.HTTP_200_OK)
        self.candidate.refresh_from_db()
        self.assertTrue(self.candidate.is_banned)
        self.assertFalse(self.candidate.is_active)

        # Login must now be rejected with 403
        anon = APIClient()
        res_login = anon.post(
            "/api/auth/login/",
            {"email": self.candidate.email, "password": "Password123!"},
            format="json",
        )
        self.assertEqual(res_login.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Multiple faces detected", res_login.data.get("error", ""))

        # Unban restores access
        res_unban = self.client.post(f"/api/operations/users/{self.candidate.id}/unban/")
        self.assertEqual(res_unban.status_code, status.HTTP_200_OK)
        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.is_banned)
        self.assertTrue(self.candidate.is_active)

    def test_notifications_summary_endpoint(self):
        self.client.force_authenticate(user=self.candidate)
        res = self.client.get("/api/auth/notifications/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("unread_messages", res.data)
        self.assertIn("pending_invites", res.data)
        self.assertIn("total_unread", res.data)
        self.assertIn("recent_badges", res.data)

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from rest_framework.test import APIClient
from rest_framework import status

from badges.models import Badge
from skills.models import SkillCategory, SkillTest
from assessments.models import TestAttempt, SkillScore

User = get_user_model()


class BadgeModelAndVerifyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="badge_tester",
            email="badge_tester@example.com",
            password="Password123!",
            role="candidate",
        )
        self.category = SkillCategory.objects.create(
            name="Algorithms", description="DSA", icon="Code"
        )
        self.test = SkillTest.objects.create(
            category=self.category,
            title="Algorithms Test",
            difficulty="medium",
            duration_minutes=30,
            test_type="coding",
        )
        self.attempt = TestAttempt.objects.create(
            user=self.user, test=self.test, status="completed"
        )
        self.score = SkillScore.objects.create(
            attempt=self.attempt,
            overall_score=86,
            sub_scores={"correctness": 90},
            ai_feedback_text="Solid work.",
        )

    def test_badge_signature_generated_and_valid(self):
        badge = Badge.objects.create(
            user=self.user,
            skill_category=self.category,
            score=self.score,
            badge_level="gold",
        )
        self.assertTrue(bool(badge.signature))
        self.assertTrue(badge.is_signature_valid())

        # Reload from DB and verify via public endpoint
        res = self.client.get(f"/api/badges/verify/{badge.verification_id}/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data.get("valid"))
        self.assertNotIn("email", res.data)

    def test_badge_unique_constraint_per_user_and_skill(self):
        Badge.objects.create(
            user=self.user,
            skill_category=self.category,
            score=self.score,
            badge_level="gold",
        )
        att2 = TestAttempt.objects.create(user=self.user, test=self.test, status="completed")
        score2 = SkillScore.objects.create(
            attempt=att2, overall_score=92, sub_scores={}, ai_feedback_text="Better"
        )
        with self.assertRaises(IntegrityError):
            Badge.objects.create(
                user=self.user,
                skill_category=self.category,
                score=score2,
                badge_level="platinum",
            )

    def test_revoked_badge_fails_verification(self):
        badge = Badge.objects.create(
            user=self.user,
            skill_category=self.category,
            score=self.score,
            badge_level="gold",
            revoked=True,
        )
        res = self.client.get(f"/api/badges/verify/{badge.verification_id}/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data.get("valid"))

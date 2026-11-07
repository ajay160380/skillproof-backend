from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from django.core.files.uploadedfile import SimpleUploadedFile
from skills.models import SkillCategory, SkillTest
from assessments.models import TestAttempt

User = get_user_model()

class AssessmentSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="candidate_assess",
            email="candidate_assess@example.com",
            password="Password123!",
            role="candidate"
        )
        self.category = SkillCategory.objects.create(name="Python", description="Python test", icon="Code")
        self.test = SkillTest.objects.create(
            category=self.category,
            title="Python Assessment",
            difficulty="medium",
            duration_minutes=30,
            test_type="communication"
        )
        self.attempt = TestAttempt.objects.create(
            user=self.user,
            test=self.test,
            status="in_progress"
        )
        self.client.force_authenticate(user=self.user)

    def test_recording_url_cannot_be_injected_via_payload(self):
        # Attacker tries to inject an arbitrary server path via recording_url
        payload = {
            "recording_url": "/etc/passwd",
            "code_submission": "print('hello')"
        }
        res = self.client.post(f"/api/assessments/{self.attempt.id}/submit/", payload)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.attempt.refresh_from_db()
        # Ensure recording_url was NOT set to the arbitrary file path
        self.assertNotEqual(self.attempt.recording_url, "/etc/passwd")
        self.assertIsNone(self.attempt.recording_url)

    def test_audio_upload_rejects_invalid_extension(self):
        invalid_file = SimpleUploadedFile("evil.exe", b"fake binary content", content_type="application/octet-stream")
        res = self.client.post(f"/api/assessments/{self.attempt.id}/submit/", {"audio_file": invalid_file}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Invalid audio format", res.data.get("error", ""))

    def test_audio_upload_accepts_valid_audio_via_storage(self):
        valid_file = SimpleUploadedFile("speech.wav", b"RIFF....WAVEfmt ....data....", content_type="audio/wav")
        res = self.client.post(f"/api/assessments/{self.attempt.id}/submit/", {"audio_file": valid_file}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.attempt.refresh_from_db()
        self.assertIsNotNone(self.attempt.recording_url)
        self.assertTrue(self.attempt.recording_url.startswith("recordings/attempt_"))

    def test_audio_storage_resolution(self):
        from assessments.storage import get_audio_storage
        from django.core.files.storage import default_storage

        # In dev/test without credentials, get_audio_storage returns default_storage
        storage = get_audio_storage()
        self.assertEqual(storage, default_storage)

        # In production (DEBUG=False) with Cloudinary credentials configured, VideoMediaCloudinaryStorage is returned
        with self.settings(
            DEBUG=False,
            CLOUDINARY_STORAGE={
                'CLOUD_NAME': 'mock_cloud',
                'API_KEY': '1234567890',
                'API_SECRET': 'mock_secret_abcdefg'
            }
        ):
            prod_storage = get_audio_storage()
            from cloudinary_storage.storage import VideoMediaCloudinaryStorage
            self.assertIsInstance(prod_storage, VideoMediaCloudinaryStorage)

    def test_scoring_deterministic_correctness_and_schema_validation(self):
        from assessments.scoring import score_coding_test, score_communication_test, CommunicationScoreSchema, CodingScoreSchema

        # 1. Correctness in coding score comes ONLY from test_pass_rate
        keystroke_log = {"events": ["a", "b", "c"], "paste_count": 0, "tab_switches": 0}
        res_zero = score_coding_test("def solution(): return True", test_pass_rate=0.0, pylint_score=8.5, keystroke_log=keystroke_log)
        self.assertEqual(res_zero["correctness"], 0)

        res_half = score_coding_test("def solution(): return True", test_pass_rate=0.5, pylint_score=8.5, keystroke_log=keystroke_log)
        self.assertEqual(res_half["correctness"], 50)

        # 2. No fake gaze detection text in feedback
        res_comm = score_communication_test(
            transcript="I am presenting my solution clearly to the engineering team.",
            filler_count=0,
            wpm=130,
            avg_sentence_length=12,
            keystroke_log={"tab_switches": 0}
        )
        self.assertNotIn("Off-Center Gaze", res_comm["feedback"])
        self.assertNotIn("AI Proctor Flag", res_comm["feedback"])

        # 3. Schema clamps out-of-range numbers
        comm_schema = CommunicationScoreSchema.model_validate({
            "clarity": 150,
            "confidence": -20,
            "structure": "80",
            "overall_score": 999,
            "ai_suspicion_level": "INVALID_LEVEL"
        })
        self.assertEqual(comm_schema.clarity, 100)
        self.assertEqual(comm_schema.confidence, 0)
        self.assertEqual(comm_schema.structure, 80)
        self.assertEqual(comm_schema.overall_score, 100)
        self.assertEqual(comm_schema.ai_suspicion_level, "none")

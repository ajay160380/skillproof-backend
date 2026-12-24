from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from rest_framework import status

from resumes.ai_utils import extract_skills_via_keywords

User = get_user_model()


class ResumeValidationAndExtractionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="resume_tester",
            email="resume_tester@example.com",
            password="Password123!",
            role="candidate",
        )
        self.client.force_authenticate(user=self.user)

    def test_keyword_extraction_captures_modern_skills(self):
        sample = (
            "Skills: Python, Django, FastAPI, SQL, PostgreSQL, Pandas, NumPy, "
            "Scikit-learn, React, Next.js, Generative AI, Prompt Engineering, Git, Communication"
        )
        skills = extract_skills_via_keywords(sample)
        for expected in ("Python", "Django", "FastAPI", "PostgreSQL", "Pandas", "React", "Generative AI"):
            self.assertIn(expected, skills)
        self.assertLessEqual(len(skills), 15)

    def test_upload_rejects_invalid_extension(self):
        bad_file = SimpleUploadedFile("script.sh", b"#!/bin/bash\necho hi", content_type="text/x-shellscript")
        res = self.client.post("/api/resumes/upload/", {"file": bad_file}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upload_rejects_oversized_file(self):
        huge = SimpleUploadedFile(
            "big.pdf",
            b"%PDF-1.4\n" + (b"0" * (6 * 1024 * 1024)),
            content_type="application/pdf",
        )
        res = self.client.post("/api/resumes/upload/", {"file": huge}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

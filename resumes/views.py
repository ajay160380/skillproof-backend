import logging
import os
import tempfile
from django.db import transaction
from django.http import HttpResponseRedirect, Http404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Resume
from .serializers import ResumeSerializer, ResumeUploadSerializer
from .tasks import process_resume_skills
from .ai_utils import extract_text_from_file
from .utils import get_resume_download_url
from skills.models import SkillTest
from skills.utils import match_skills_to_tests

logger = logging.getLogger(__name__)


class ResumeUploadView(generics.CreateAPIView):
    serializer_class = ResumeUploadSerializer
    permission_classes = [IsAuthenticated]
    throttle_scope = 'ai_endpoints'

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        extracted_text = ""
        uploaded_file = request.FILES.get('file')
        if uploaded_file:
            try:
                ext = os.path.splitext(uploaded_file.name)[1].lower().lstrip('.') or 'pdf'
                with tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}") as tmp:
                    for chunk in uploaded_file.chunks():
                        tmp.write(chunk)
                    tmp.flush()
                    tmp_path = tmp.name
                try:
                    extracted_text = extract_text_from_file(tmp_path)
                finally:
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
            except Exception:
                logger.exception("Direct text extraction error during resume upload")
            finally:
                try:
                    uploaded_file.seek(0)
                except Exception:
                    pass

        # Save new resume FIRST inside a transaction, then delete old ones only after save succeeds
        with transaction.atomic():
            old_resume_ids = list(
                Resume.objects.filter(user=request.user).values_list('id', flat=True)
            )
            resume = serializer.save(user=request.user, extracted_text=extracted_text)
            if old_resume_ids:
                Resume.objects.filter(id__in=old_resume_ids).delete()

        # Dispatch task asynchronously via Celery
        try:
            process_resume_skills.delay(resume.id)
        except Exception:
            logger.exception("Celery dispatch failed for resume %s", resume.id)

        resume.refresh_from_db()
        return Response(ResumeSerializer(resume).data, status=status.HTTP_201_CREATED)


class ResumeViewFileView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        resume = Resume.objects.filter(user=request.user).order_by('-uploaded_at').first()
        if not resume or not resume.file:
            raise Http404("Resume not found")
        signed_url = get_resume_download_url(resume.file)
        return HttpResponseRedirect(signed_url)


class ResumeReparseView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = 'ai_endpoints'

    def post(self, request, *args, **kwargs):
        resume = Resume.objects.filter(user=request.user).order_by('-uploaded_at').first()
        if not resume:
            return Response({"detail": "No resume found."}, status=status.HTTP_404_NOT_FOUND)

        resume.parsing_status = 'pending'
        resume.save(update_fields=['parsing_status'])
        try:
            process_resume_skills.delay(resume.id)
        except Exception:
            logger.exception("Celery dispatch failed during resume reparse for %s", resume.id)

        resume.refresh_from_db()
        serializer = ResumeSerializer(resume)
        return Response(serializer.data, status=status.HTTP_202_ACCEPTED)


class MyResumeView(generics.RetrieveAPIView):
    serializer_class = ResumeSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return Resume.objects.filter(user=self.request.user).order_by('-uploaded_at').first()

    def get(self, request, *args, **kwargs):
        resume = self.get_object()
        if not resume:
            return Response({"detail": "No resume found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = self.get_serializer(resume)
        return Response(serializer.data)

    def delete(self, request, *args, **kwargs):
        resume = self.get_object()
        if resume:
            resume.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

class SuggestedTestsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        resume = Resume.objects.filter(user=request.user).order_by('-uploaded_at').first()
        if not resume or not resume.extracted_skills:
            return Response([])
            
        matched_tests = match_skills_to_tests(resume.extracted_skills)
        
        from assessments.models import SkillScore
        user_scores = {
            s.attempt.test_id: s.overall_score
            for s in SkillScore.objects.filter(attempt__user=request.user, attempt__status='completed')
        }
        
        tests_data = []
        for test in matched_tests:
            linked_jobs = list(test.job_listings.filter(is_active=True).values('id', 'role_title', 'company_name'))
            tests_data.append({
                'id': test.id,
                'title': test.title,
                'category': test.category.name if test.category else '',
                'category_slug': test.category.slug if test.category else '',
                'difficulty': test.difficulty,
                'duration_minutes': test.duration_minutes,
                'test_type': test.test_type,
                'user_score': user_scores.get(test.id),
                'is_completed': test.id in user_scores,
                'unlocked_jobs': linked_jobs,
                'unlocked_jobs_count': len(linked_jobs)
            })
            
        return Response(tests_data)

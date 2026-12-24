import json
import logging
from datetime import timedelta
from django.utils import timezone
from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncMonth
from django.core.cache import cache
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from .models import TestAttempt, SkillScore
from .serializers import TestAttemptSerializer, StartAttemptSerializer, SubmitAttemptSerializer
from skills.models import SkillTest
from .tasks import process_test_attempt

logger = logging.getLogger(__name__)

class MyAttemptsListView(generics.ListAPIView):
    serializer_class = TestAttemptSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return TestAttempt.objects.filter(
            user=self.request.user
        ).select_related(
            'test', 'test__category', 'score'
        ).order_by('-started_at')

class AttemptDetailView(generics.RetrieveAPIView):
    serializer_class = TestAttemptSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return TestAttempt.objects.filter(
            user=self.request.user
        ).select_related('test', 'test__category', 'score')

class StartAttemptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = StartAttemptSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        test_id = serializer.validated_data['test_id']
        test = get_object_or_404(SkillTest, id=test_id, is_active=True)
        
        # 1. Resume existing in-progress attempt if one exists
        existing_in_progress = TestAttempt.objects.filter(
            user=request.user,
            test=test,
            status='in_progress'
        ).first()
        if existing_in_progress:
            return Response({
                'attempt_id': existing_in_progress.id,
                'resumed': True,
                'message': 'Resumed existing in-progress assessment attempt.'
            }, status=status.HTTP_200_OK)

        # 2. Enforce cooldown and max attempts
        max_attempts = getattr(test, 'max_attempts', 3)
        cooldown_days = getattr(test, 'cooldown_days', 30)
        cooldown_cutoff = timezone.now() - timedelta(days=cooldown_days)

        SYSTEM_FAILURE_REASONS = [
            'runner_unavailable',
            'timeout',
            'processing_error',
            'audio_missing',
            'recording_not_found',
        ]

        recent_attempts_count = TestAttempt.objects.filter(
            Q(started_at__gte=cooldown_cutoff) | Q(completed_at__gte=cooldown_cutoff) | Q(started_at__isnull=True),
            user=request.user,
            test=test,
        ).filter(
            Q(score__isnull=False) |
            (Q(status='failed') & ~Q(failure_reason__in=SYSTEM_FAILURE_REASONS))
        ).distinct().count()

        if recent_attempts_count >= max_attempts:
            return Response({
                'error': f'Maximum allowed attempts ({max_attempts}) reached for this assessment. You may retake it after the {cooldown_days}-day cooldown period.'
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        # 3. Create fresh attempt (assign a non-repeating, resume-aware coding question)
        assigned_question = None
        if test.test_type == 'coding':
            from .runner import detect_language
            from .question_bank import pick_question_for_attempt
            lang = detect_language(test.category.name if test.category else '', test.title or '')
            assigned_question = pick_question_for_attempt(request.user, test, language=lang)

        attempt = TestAttempt.objects.create(
            user=request.user,
            test=test,
            status='in_progress',
            started_at=timezone.now(),
            assigned_question=assigned_question,
        )
        return Response({
            'attempt_id': attempt.id,
            'resumed': False,
            'assigned_question': assigned_question,
        }, status=status.HTTP_201_CREATED)


class RunCodeView(APIView):
    """
    Runs candidate code against sample/assigned test cases using the external Piston sandbox
    without completing or consuming the attempt.
    """
    permission_classes = [IsAuthenticated]
    throttle_scope = 'code_submit'

    def post(self, request):
        from .runner import PistonRunner, RunnerUnavailableError, detect_language

        code = request.data.get('code_submission', '')
        attempt_id = request.data.get('attempt_id')
        if not isinstance(code, str) or not code.strip():
            return Response(
                {"error": "Please write some code before running."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        test_cases = []
        language = 'python'

        if attempt_id:
            attempt = get_object_or_404(TestAttempt, pk=attempt_id, user=request.user)
            assigned = attempt.assigned_question if isinstance(attempt.assigned_question, dict) else None
            test_cases = (assigned.get('test_cases') if assigned else None) or attempt.test.test_cases or []
            language = (assigned.get('language') if assigned else None) or detect_language(
                attempt.test.category.name if attempt.test.category else '',
                attempt.test.title or '',
            )
        else:
            test_id = request.data.get('test_id')
            if test_id:
                test = get_object_or_404(SkillTest, pk=test_id, is_active=True)
                test_cases = test.test_cases or []
                language = detect_language(test.category.name if test.category else '', test.title or '')

        if not test_cases:
            return Response(
                {"error": "No automated test cases are configured for this assessment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            runner = PistonRunner()
            result = runner.run_tests(code, test_cases, language=language)
        except RunnerUnavailableError as exc:
            return Response(
                {
                    "error": "runner_unavailable",
                    "message": "Automated code sandbox is temporarily unavailable. Please try again in a moment.",
                    "detail": str(exc),
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response({
            "passed": result.passed,
            "total": result.total,
            "pass_rate": result.pass_rate,
            "language": language,
            "details": result.details,
        }, status=status.HTTP_200_OK)

class SubmitAttemptView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = 'code_submit'

    ALLOWED_AUDIO_EXTENSIONS = {'.webm', '.wav', '.mp3', '.m4a', '.ogg'}
    ALLOWED_AUDIO_MIMES = {
        'audio/webm', 'audio/wav', 'audio/x-wav', 'audio/mpeg', 'audio/mp3',
        'audio/ogg', 'audio/mp4', 'audio/x-m4a', 'video/webm'
    }
    MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10 MB

    def post(self, request, pk):
        from django.db import transaction

        # Handle audio file validation before locking the attempt row
        audio_file = request.FILES.get('audio_file')
        if audio_file:
            import os
            import uuid
            from .storage import get_audio_storage

            ext = os.path.splitext(audio_file.name)[1].lower()
            if ext not in self.ALLOWED_AUDIO_EXTENSIONS:
                return Response(
                    {"error": f"Invalid audio format '{ext}'. Allowed formats: {', '.join(sorted(self.ALLOWED_AUDIO_EXTENSIONS))}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if audio_file.content_type and audio_file.content_type.lower() not in self.ALLOWED_AUDIO_MIMES:
                return Response(
                    {"error": f"Invalid audio content-type '{audio_file.content_type}'."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if audio_file.size > self.MAX_AUDIO_SIZE:
                return Response(
                    {"error": "Audio file exceeds maximum allowed size of 10 MB."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Strictly validate payload — NEVER silently drop invalid fields
        serializer = SubmitAttemptSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        # Atomic row lock prevents double-submit race conditions
        with transaction.atomic():
            attempt = get_object_or_404(
                TestAttempt.objects.select_for_update(),
                pk=pk,
                user=request.user,
            )
            if attempt.status != 'in_progress':
                return Response(
                    {"error": "Only in_progress attempts can be submitted."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if audio_file:
                storage_key = f"recordings/attempt_{attempt.id}_{uuid.uuid4().hex[:8]}{ext}"
                saved_key = get_audio_storage().save(storage_key, audio_file)
                attempt.recording_url = saved_key

            attempt.code_submission = serializer.validated_data.get('code_submission', attempt.code_submission)
            attempt.project_url = serializer.validated_data.get('project_url', attempt.project_url)

            keystrokes = serializer.validated_data.get('keystroke_log', attempt.keystroke_log) or {}
            if not isinstance(keystrokes, dict):
                return Response(
                    {"error": "keystroke_log must be a JSON object."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            cheating_flags = serializer.validated_data.get('cheating_flags')
            if not cheating_flags and 'cheating_flags' in request.data:
                try:
                    cheating_flags = json.loads(request.data['cheating_flags'])
                except (json.JSONDecodeError, ValueError, TypeError):
                    pass
            if cheating_flags:
                keystrokes['frontend_cheating_flags'] = cheating_flags

            attempt.keystroke_log = keystrokes
            attempt.status = 'processing'
            attempt.completed_at = timezone.now()
            attempt.save()

        # Dispatch Celery task outside transaction lock
        process_test_attempt.delay(attempt.id)

        return Response({
            "message": "Attempt submitted successfully and is processing.",
            "status": "processing",
            "attempt_id": attempt.id,
        }, status=status.HTTP_200_OK)

class StatusCheckView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, pk):
        attempt = get_object_or_404(TestAttempt, pk=pk, user=request.user)
        message = ""
        if attempt.status == 'failed' and attempt.failure_reason == 'runner_unavailable':
            message = "Automated code evaluation is temporarily unavailable."
        return Response({
            'status': attempt.status,
            'failure_reason': attempt.failure_reason,
            'message': message
        })

class AnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        cache_key = f'analytics_user_{user.id}'
        cached = cache.get(cache_key)
        if cached:
            return Response(cached)
        
        # Monthly score trend
        monthly_trends = SkillScore.objects.filter(attempt__user=user).annotate(
            month=TruncMonth('generated_at')
        ).values('month').annotate(
            avg_score=Avg('overall_score'),
            count=Count('id')
        ).order_by('month')
        
        trends = [{
            'date': item['month'].strftime('%Y-%m'),
            'score': round(item['avg_score']),
            'tests_taken': item['count']
        } for item in monthly_trends if item['month']]

        # Skill breakdown
        skills = SkillScore.objects.filter(attempt__user=user).values(
            'attempt__test__category__name'
        ).annotate(
            avg_score=Avg('overall_score'),
            count=Count('id')
        ).order_by('-avg_score')
        
        radar = [{
            'subject': item['attempt__test__category__name'],
            'score': round(item['avg_score']),
            'fullMark': 100
        } for item in skills]
        
        # Calculate rank percentile
        user_avg = SkillScore.objects.filter(attempt__user=user).aggregate(Avg('overall_score'))['overall_score__avg']
        rank_percentile = 100
        if user_avg is not None:
            all_avgs = list(SkillScore.objects.values('attempt__user').annotate(avg=Avg('overall_score')).values_list('avg', flat=True))
            better_count = sum(1 for avg in all_avgs if avg > user_avg)
            total_users = len(all_avgs)
            if total_users > 1:
                rank_percentile = max(1, int((better_count / total_users) * 100))
            else:
                rank_percentile = 1

        # Calculate matching jobs
        passed_tests = TestAttempt.objects.filter(
            user=user, 
            status='completed', 
            score__overall_score__gte=60
        ).values_list('test_id', flat=True)
        
        from jobs.models import JobListing
        matching_jobs_count = JobListing.objects.filter(
            is_active=True, 
            required_tests__in=passed_tests
        ).distinct().count()

        result = {
            'trends': trends,
            'radar': radar,
            'total_tests': sum(item['count'] for item in skills) if skills else 0,
            'rank_percentile': rank_percentile,
            'matching_jobs_count': matching_jobs_count
        }
        
        # Cache for 60 seconds to reduce DB load on repeated dashboard visits
        cache.set(cache_key, result, 60)
        return Response(result)

class SkillInsightsView(APIView):
    """
    AI-powered Skill Gap Analyzer & Personalized Learning Roadmap.
    Returns cached insights or generates fresh ones when the user
    has completed new assessments since last generation.
    """
    permission_classes = [IsAuthenticated]
    throttle_scope = 'ai_endpoints'

    def get(self, request):
        user = request.user
        if user.role != 'candidate':
            return Response(
                {"error": "Skill insights are only available for candidates."},
                status=status.HTTP_403_FORBIDDEN
            )

        from .insights import generate_skill_insights
        try:
            result = generate_skill_insights(user)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Skill insights generation error: {e}")
            return Response(
                {"error": "Failed to generate skill insights. Please try again later."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        if result is None:
            return Response({
                "empty": True,
                "message": "Complete at least one assessment to unlock your personalized Skill Insights."
            })

        return Response(result)

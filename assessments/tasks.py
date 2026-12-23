import os
import logging
import wave
from datetime import timedelta
from celery import shared_task
from django.db import transaction
from django.utils import timezone
from .models import TestAttempt, SkillScore
from .ai_utils import transcribe_audio, calculate_speech_metrics
from .scoring import score_communication_test
from badges.models import Badge

logger = logging.getLogger(__name__)


def _get_audio_duration_seconds(file_path: str) -> float:
    """
    Determine real audio duration in seconds.
    Tries mutagen (if installed), then stdlib wave for WAV files.
    Falls back to 30.0s with a warning if the format cannot be inspected.
    """
    if not file_path or not os.path.exists(file_path):
        return 30.0

    # 1. Optional mutagen support (handles mp3, webm, ogg, m4a, wav, etc.)
    try:
        import mutagen
        audio = mutagen.File(file_path)
        if audio is not None and getattr(audio, 'info', None) and audio.info.length:
            return max(float(audio.info.length), 1.0)
    except Exception:
        pass

    # 2. Stdlib WAV reader
    try:
        with wave.open(file_path, 'rb') as wav_file:
            frames = wav_file.getnframes()
            rate = wav_file.getframerate()
            if rate > 0 and frames > 0:
                return max(frames / float(rate), 1.0)
    except Exception:
        pass

    logger.warning("Could not determine audio duration for %s; falling back to 30.0s", os.path.basename(file_path))
    return 30.0


@shared_task
def process_test_attempt(attempt_id: int):
    """
    Processes test attempt asynchronously.
    Idempotent and atomic.
    """
    try:
        attempt = TestAttempt.objects.select_related('test', 'user', 'test__category').get(pk=attempt_id)
    except TestAttempt.DoesNotExist:
        logger.error(f"TestAttempt {attempt_id} does not exist.")
        return

    # Idempotency check: if already scored or finished, skip
    if SkillScore.objects.filter(attempt=attempt).exists():
        logger.info(f"Attempt {attempt_id} already has a SkillScore. Skipping (idempotent).")
        return

    if attempt.status in ('completed', 'failed'):
        logger.info(f"Attempt {attempt_id} already in final status '{attempt.status}'. Skipping.")
        return

    try:
        keystroke_log = attempt.keystroke_log or {}
        frontend_cheating_flags = {}
        if isinstance(keystroke_log, dict):
            frontend_cheating_flags = keystroke_log.pop('frontend_cheating_flags', {})

        if attempt.test.test_type == 'communication':
            audio_key = attempt.recording_url
            if not audio_key:
                attempt.status = 'failed'
                attempt.failure_reason = 'audio_missing'
                attempt.save(update_fields=['status', 'failure_reason'])
                raise ValueError(f"Audio recording not found on attempt {attempt_id}")

            from assessments.storage import get_audio_storage
            import tempfile

            storage = get_audio_storage()
            file_ext = os.path.splitext(audio_key)[1] or '.wav'
            temp_path = None
            try:
                if storage.exists(audio_key):
                    with storage.open(audio_key, 'rb') as storage_file:
                        with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_audio:
                            temp_path = temp_audio.name
                            for chunk in iter(lambda: storage_file.read(64 * 1024), b''):
                                temp_audio.write(chunk)
                elif os.path.exists(audio_key):
                    temp_path = audio_key
                else:
                    attempt.status = 'failed'
                    attempt.failure_reason = 'recording_not_found'
                    attempt.save(update_fields=['status', 'failure_reason'])
                    raise FileNotFoundError(f"Recording file not found in storage: {audio_key}")

                duration_seconds = _get_audio_duration_seconds(temp_path)
                transcript = transcribe_audio(temp_path)
            finally:
                if temp_path and temp_path != audio_key and os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except OSError:
                        pass

            attempt.raw_transcript = transcript
            attempt.save(update_fields=['raw_transcript'])

            metrics = calculate_speech_metrics(transcript, duration_seconds)
            result = score_communication_test(
                transcript,
                metrics['filler_word_count'],
                metrics['words_per_minute'],
                metrics['avg_sentence_length'],
                keystroke_log
            )

            score_val = result.get('overall_score', 0)
            final_cheating_flags = result.get("cheating_flags", {}) or {}
            final_cheating_flags.update(frontend_cheating_flags)

            # Atomic database transaction for score + attempt update + badge creation
            with transaction.atomic():
                score = SkillScore.objects.create(
                    attempt=attempt,
                    overall_score=score_val,
                    sub_scores={
                        "clarity": result.get("clarity", 0),
                        "confidence": result.get("confidence", 0),
                        "structure": result.get("structure", 0)
                    },
                    ai_feedback_text=result.get("feedback", ""),
                    cheating_flags=final_cheating_flags,
                    scoring_method=result.get("scoring_method", "ai")
                )

                attempt.status = 'completed'
                attempt.completed_at = timezone.now()
                attempt.save(update_fields=['status', 'completed_at'])

                # Create or upgrade Badge if passing (score >= 60)
                if score_val >= 60 and attempt.test.category:
                    badge_level = 'bronze'
                    if score_val >= 90:
                        badge_level = 'platinum'
                    elif score_val >= 80:
                        badge_level = 'gold'
                    elif score_val >= 70:
                        badge_level = 'silver'

                    existing_badge = Badge.objects.filter(
                        user=attempt.user,
                        skill_category=attempt.test.category
                    ).first()

                    if existing_badge:
                        existing_score = existing_badge.score.overall_score if existing_badge.score else 0
                        if score_val > existing_score:
                            existing_badge.score = score
                            existing_badge.badge_level = badge_level
                            existing_badge.issued_at = timezone.now()
                            existing_badge.signature = None
                            existing_badge.save()
                    else:
                        Badge.objects.create(
                            user=attempt.user,
                            skill_category=attempt.test.category,
                            score=score,
                            badge_level=badge_level
                        )

            # Hook for Job Applications
            try:
                from jobs.services import update_job_applications
                update_job_applications(attempt.user.id)
            except Exception as hook_err:
                logger.error(f"Error in update_job_applications hook: {hook_err}")

        elif attempt.test.test_type == 'coding':
            from assessments.runner import PistonRunner, RunnerUnavailableError, detect_language
            from assessments.scoring import score_coding_test

            code_submission = attempt.code_submission or ''
            assigned = attempt.assigned_question if isinstance(attempt.assigned_question, dict) else None
            test_cases = (assigned.get('test_cases') if assigned else None) or attempt.test.test_cases or []
            language = (assigned.get('language') if assigned else None) or detect_language(
                attempt.test.category.name if attempt.test.category else '',
                attempt.test.title or ''
            )

            try:
                runner = PistonRunner()
                run_result = runner.run_tests(code_submission, test_cases, language=language)
            except RunnerUnavailableError as runner_err:
                attempt.status = 'failed'
                attempt.failure_reason = 'runner_unavailable'
                attempt.save(update_fields=['status', 'failure_reason'])
                logger.warning(f"Coding attempt {attempt_id} failed (runner_unavailable): {runner_err}")
                return

            result = score_coding_test(
                code=code_submission,
                test_pass_rate=run_result.pass_rate,
                pylint_score=7.5,
                keystroke_log=keystroke_log,
            )

            score_val = result.get('overall_score', 0)
            final_cheating_flags = result.get("cheating_flags", {}) or {}
            final_cheating_flags.update(frontend_cheating_flags)

            with transaction.atomic():
                score = SkillScore.objects.create(
                    attempt=attempt,
                    overall_score=score_val,
                    sub_scores={
                        "correctness": result.get("correctness", round(run_result.pass_rate * 100)),
                        "code_quality": result.get("code_quality", 0),
                        "debugging": result.get("debugging", 0),
                        "tests_passed": run_result.passed,
                        "tests_total": run_result.total,
                    },
                    ai_feedback_text=result.get("feedback", ""),
                    cheating_flags=final_cheating_flags,
                    scoring_method=result.get("scoring_method", "ai")
                )

                attempt.status = 'completed'
                attempt.completed_at = timezone.now()
                attempt.save(update_fields=['status', 'completed_at'])

                # Create or upgrade Badge if passing (score >= 60)
                if score_val >= 60 and attempt.test.category:
                    badge_level = 'bronze'
                    if score_val >= 90:
                        badge_level = 'platinum'
                    elif score_val >= 80:
                        badge_level = 'gold'
                    elif score_val >= 70:
                        badge_level = 'silver'

                    existing_badge = Badge.objects.filter(
                        user=attempt.user,
                        skill_category=attempt.test.category
                    ).first()

                    if existing_badge:
                        existing_score = existing_badge.score.overall_score if existing_badge.score else 0
                        if score_val > existing_score:
                            existing_badge.score = score
                            existing_badge.badge_level = badge_level
                            existing_badge.issued_at = timezone.now()
                            existing_badge.signature = None
                            existing_badge.save()
                    else:
                        Badge.objects.create(
                            user=attempt.user,
                            skill_category=attempt.test.category,
                            score=score,
                            badge_level=badge_level
                        )

            try:
                from jobs.services import update_job_applications
                update_job_applications(attempt.user.id)
            except Exception as hook_err:
                logger.error(f"Error in update_job_applications hook: {hook_err}")

    except Exception as e:
        logger.error(f"Error processing attempt {attempt_id}: {e}", exc_info=True)
        if 'attempt' in locals() and attempt.status != 'completed':
            attempt.status = 'failed'
            if not attempt.failure_reason:
                attempt.failure_reason = 'processing_error'
            attempt.save(update_fields=['status', 'failure_reason'])


@shared_task
def cleanup_stuck_attempts() -> int:
    """
    Finds attempts stuck in 'in_progress' or 'processing' past test.duration_minutes + 15 minutes grace period.
    Marks them 'failed' with failure_reason='timeout'.
    """
    now = timezone.now()
    stuck_attempts = TestAttempt.objects.filter(
        status__in=['in_progress', 'processing']
    ).select_related('test')

    cleaned_count = 0
    for att in stuck_attempts:
        duration = (att.test.duration_minutes if att.test else 30) + 15  # 15 min grace
        cutoff = att.started_at or att.completed_at
        if cutoff and (now - cutoff) > timedelta(minutes=duration):
            att.status = 'failed'
            att.failure_reason = 'timeout'
            att.save(update_fields=['status', 'failure_reason'])
            cleaned_count += 1
            logger.info(f"Marked timed-out attempt {att.id} as failed (timeout).")

    return cleaned_count

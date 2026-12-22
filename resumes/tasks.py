import logging
import os
import tempfile
import requests
from celery import shared_task
from .models import Resume
from .ai_utils import extract_text_from_file, extract_skills_via_ai
from .utils import get_resume_download_url

logger = logging.getLogger(__name__)


@shared_task
def process_resume_skills(resume_id: int):
    resume = None
    try:
        resume = Resume.objects.get(id=resume_id)
        resume.parsing_status = 'processing'
        resume.save(update_fields=['parsing_status'])

        text = resume.extracted_text or ""

        # If text is not already extracted, read through storage API or signed URL
        if not text:
            ext = os.path.splitext(resume.file.name)[1].lower().lstrip('.') or 'pdf'
            tmp_path = None
            success = False
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}") as tmp:
                    tmp_path = tmp.name

                    # 1. Try Django storage API first (works for Cloudinary and local dev)
                    try:
                        with resume.file.open('rb') as stored_file:
                            content = stored_file.read()
                            if content:
                                tmp.write(content)
                                success = True
                    except Exception as read_err:
                        logger.warning("Storage read failed for resume %s: %s", resume_id, read_err)

                    # 2. Fallback to signed Cloudinary download URL
                    if not success and hasattr(resume.file, 'url'):
                        urls_to_try = []
                        signed_url = get_resume_download_url(resume.file.url)
                        if signed_url:
                            urls_to_try.append(signed_url)
                        urls_to_try.append(resume.file.url)

                        for u in urls_to_try:
                            try:
                                response = requests.get(u, timeout=10)
                                if response.status_code == 200 and response.content:
                                    tmp.write(response.content)
                                    success = True
                                    break
                            except Exception as req_err:
                                logger.warning("Error fetching resume URL for %s: %s", resume_id, req_err)

                    tmp.flush()

                if success and tmp_path:
                    text = extract_text_from_file(tmp_path)
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

            resume.extracted_text = text
            resume.save(update_fields=['extracted_text'])

        # Extract skills using Groq / keyword fallback
        skills = extract_skills_via_ai(text)
        resume.extracted_skills = skills
        resume.parsing_status = 'completed'
        resume.save(update_fields=['extracted_skills', 'parsing_status'])
        logger.info("Successfully processed resume %s: found %d skills", resume_id, len(skills))

    except Exception:
        logger.exception("Failed to process resume %s", resume_id)
        if resume is not None:
            resume.parsing_status = 'failed'
            resume.save(update_fields=['parsing_status'])


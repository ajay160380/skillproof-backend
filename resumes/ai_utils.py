import json
import logging
import re
from django.conf import settings

logger = logging.getLogger(__name__)

def extract_text_from_file(file_path: str) -> str:
    ext = file_path.lower().split('.')[-1]
    if ext == 'pdf':
        try:
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            return text
        except Exception as e:
            logger.exception("Error reading PDF: %s", e)
            return ""
    elif ext == 'docx':
        try:
            from docx import Document
            doc = Document(file_path)
            text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
            return text
        except Exception as e:
            logger.exception("Error reading DOCX: %s", e)
            return ""
    return ""

def extract_skills_via_keywords(text: str) -> list:
    # Comprehensive fallback keyword list
    common_skills = [
        "Python", "Java", "C++", "C#", "JavaScript", "TypeScript", "React", "Next.js", "React Native",
        "Angular", "Vue", "Node.js", "Django", "Django REST Framework", "FastAPI", "Flask", "Spring",
        "REST APIs", "WebSockets", "SQL", "MySQL", "PostgreSQL", "MongoDB", "Pandas", "NumPy",
        "Scikit-learn", "TensorFlow", "Feature Engineering", "Data Visualization", "MS Excel",
        "Generative AI", "Prompt Engineering", "LLM Integration", "Machine Learning", "Data Science",
        "AWS", "Azure", "GCP", "Firebase", "Docker", "Kubernetes", "CI/CD", "Git", "GitHub",
        "Linux", "Cybersecurity", "Blockchain", "DevOps", "HTML", "CSS", "Tailwind",
        "UI/UX Design", "Communication", "Problem Solving", "Debugging"
    ]
    extracted = []
    text_lower = text.lower()
    for skill in common_skills:
        if re.search(r'\b' + re.escape(skill.lower()) + r'\b', text_lower):
            extracted.append(skill)
    return extracted[:15]

def extract_skills_via_ai(text: str) -> list:
    if not text or not text.strip():
        return []
    if not settings.GROQ_API_KEY:
        return extract_skills_via_keywords(text)
        
    prompt = f"""
    Extract a clean, comprehensive list of the 10 to 15 most relevant technical skills (programming languages, frameworks, databases, data/ML tools, AI/cloud/DevOps tools) mentioned in this resume text.
    Include "Communication" if it is explicitly listed under skills. Skip filler soft skills like "Time Management", "Adaptability", or "Teamwork".
    Return ONLY a JSON array of concise skill strings (no markdown, no explanation, max 15 skills), ordered by prominence:

    Resume text: {text[:6000]}

    Example output format: ["Python", "Django", "FastAPI", "SQL", "PostgreSQL", "Pandas", "NumPy", "Scikit-learn", "React", "Next.js", "Generative AI", "Git & GitHub", "REST APIs"]
    """
    
    try:
        from config.ai_service import call_groq_json
        skills_list = call_groq_json([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=400)
        if isinstance(skills_list, list) and len(skills_list) > 0:
            # Deduplicate preserving order
            seen = set()
            clean = []
            for s in skills_list[:15]:
                val = str(s).strip()
                if val and val.lower() not in seen:
                    seen.add(val.lower())
                    clean.append(val)
            return clean
    except Exception as e:
        logger.warning("Groq skill extraction failed: %s", e)

    return extract_skills_via_keywords(text)

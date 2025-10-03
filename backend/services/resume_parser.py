from __future__ import annotations
from typing import Dict, List
from backend.models.resumes import ResumeData, PersonalInfo, EducationEntry, ExperienceEntry, Skills
from backend.config.settings import settings
import logging
import re

# Optional heavy parsers could be plugged here
try:
    import docx  # python-docx
except ImportError:
    docx = None

try:
    import PyPDF2
except ImportError:
    PyPDF2 = None

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(\+?\d[\d\s\-()]{7,}\d)")

class ResumeParser:
    @staticmethod
    async def parse_with_llm(text: str) -> ResumeData | None:
        """Use Gemini to extract a structured resume JSON. Returns None on failure or if not configured."""
        api_key = settings.GEMINI_API_KEY
        model_name = settings.GEMINI_MODEL or "gemini-2.5-flash-lite"
        if not api_key:
            return None
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            # Use JSON response configuration to force strict JSON
            generation_config = {
                "response_mime_type": "application/json",
                "temperature": 0.1,
            }
            model = genai.GenerativeModel(model_name, generation_config=generation_config)
            prompt = (
                "You are an expert resume parser. Extract structured data as JSON strictly matching this schema:\n"
                "{ personal_info: { full_name: string, email: string|null, phone: string|null, city: string|null, country: string|null },\n"
                "  education: [ { level: string, institution: string|null, specialization: string|null, score: string|null, start_date: string|null, end_date: string|null, current: boolean } ],\n"
                "  experience: [ { company: string, title: string, start_date: string|null, end_date: string|null, current: boolean, responsibilities: string|null, achievements: string|null } ],\n"
                "  skills: { technical: string[], non_technical: string[] },\n"
                "  custom_sections: [ { name: string, items: string[] } ] }\n"
                "Dates should be ISO strings (YYYY-MM-DD) if you can infer, else null. If data is missing, use sensible null/empty defaults. Respond with ONLY JSON.\n\n"
                f"Resume text:\n{text}"
            )
            # Gemini Python SDK is synchronous; run in a thread so we don't block the event loop.
            import anyio
            response = await anyio.to_thread.run_sync(lambda: model.generate_content(prompt))
            content = getattr(response, 'text', None)
            if not content:
                return None
            import json
            parsed = json.loads(content)
            return ResumeData.model_validate(parsed)
        except Exception:
            return None
    @staticmethod
    def parse_text(text: str) -> ResumeData:
        # Very basic heuristic parser; used as fallback when LLM is unavailable
        data = ResumeData()
        # Extract email/phone
        email = EMAIL_RE.search(text)
        phone = PHONE_RE.search(text)
        if email:
            data.personal_info.email = email.group(0)
        if phone:
            data.personal_info.phone = phone.group(0)
        # Attempt to find name (first non-empty line)
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if lines:
            data.personal_info.full_name = lines[0][:128]
        # Section heuristics
        sections: Dict[str, List[str]] = { 'education': [], 'experience': [], 'skills': [], 'other': [] }
        current = 'other'
        for ln in lines:
            low = ln.lower()
            if 'education' in low:
                current = 'education'; continue
            if 'experience' in low or 'work' in low:
                current = 'experience'; continue
            if 'skill' in low:
                current = 'skills'; continue
            sections[current].append(ln)
        # Populate education/experience/skills
        if sections['education']:
            # Heuristic: first line might contain institution
            edu_lines = sections['education']
            inst = edu_lines[0] if edu_lines else None
            edu = EducationEntry(
                institution=(inst[:256] if inst else None),
                specialization='; '.join(edu_lines)[:512]
            )
            data.education.append(edu)
        if sections['experience']:
            exp = ExperienceEntry(company='', title='', responsibilities='; '.join(sections['experience'])[:1000])
            data.experience.append(exp)
        if sections['skills']:
            # Split by commas/semicolons
            skills = re.split(r"[,;]", ' '.join(sections['skills']))
            data.skills.technical = [s.strip() for s in skills if s.strip()][:50]
        return data

    @staticmethod
    def parse_docx_bytes(content: bytes) -> str:
        if not docx:
            return ''
        from io import BytesIO
        f = BytesIO(content)
        document = docx.Document(f)
        return '\n'.join(p.text for p in document.paragraphs)

    @staticmethod
    def parse_pdf_bytes(content: bytes) -> str:
        if not PyPDF2:
            return ''
        from io import BytesIO
        f = BytesIO(content)
        reader = PyPDF2.PdfReader(f)
        chunks = []
        for page in reader.pages:
            try:
                chunks.append(page.extract_text() or '')
            except Exception:
                continue
        return '\n'.join(chunks)

    @staticmethod
    async def parse(content: bytes, filename: str) -> ResumeData:
        name = (filename or '').lower()
        text = ''
        if name.endswith('.pdf'):
            text = ResumeParser.parse_pdf_bytes(content)
        elif name.endswith('.doc') or name.endswith('.docx'):
            text = ResumeParser.parse_docx_bytes(content)
        else:
            try:
                text = content.decode('utf-8', errors='ignore')
            except Exception:
                text = ''
        # First try LLM if configured
        llm_data = await ResumeParser.parse_with_llm(text)
        if llm_data:
            return llm_data
        # Fallback to heuristic
        return ResumeParser.parse_text(text)

    @staticmethod
    async def tailor_with_llm(data: ResumeData, job_description: str) -> ResumeData | None:
        api_key = settings.GEMINI_API_KEY
        model_name = settings.GEMINI_MODEL or "gemini-2.5-flash-lite"
        if not api_key:
            return None
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            generation_config = {
                "response_mime_type": "application/json",
                "temperature": 0.2,
            }
            model = genai.GenerativeModel(model_name, generation_config=generation_config)
            import json
            schema = (
                "Return ONLY JSON for this schema: "
                "{ personal_info: { full_name: string, email: string|null, phone: string|null, city: string|null, country: string|null },\n"
                "  education: [ { level: string, institution: string|null, specialization: string|null, score: string|null, start_date: string|null, end_date: string|null, current: boolean } ],\n"
                "  experience: [ { company: string, title: string, start_date: string|null, end_date: string|null, current: boolean, responsibilities: string|null, achievements: string|null } ],\n"
                "  skills: { technical: string[], non_technical: string[] },\n"
                "  custom_sections: [ { name: string, items: string[] } ] }"
            )
            # Ensure pydantic dates are JSON-serializable
            data_json = json.dumps(data.model_dump(mode='json'), ensure_ascii=False)
            prompt = (
                f"You are a resume assistant. Tailor the provided resume JSON to better match the job description. Keep truthful content; reorganize, emphasize relevant experience, and suggest concise improvements. {schema}\n\n"
                f"Job Description:\n{job_description}\n\n"
                f"Current Resume JSON:\n{data_json}"
            )
            import anyio
            response = await anyio.to_thread.run_sync(lambda: model.generate_content(prompt))
            content = getattr(response, 'text', None)
            if not content:
                return None
            updated = json.loads(content)
            return ResumeData.model_validate(updated)
        except Exception:
            return None

    @staticmethod
    async def generate_cover_letter(resume: ResumeData, company: str, position: str, job_description: str) -> str | None:
        api_key = settings.GEMINI_API_KEY
        # Try configured model first; if it fails, fall back to known stable models
        configured_model = settings.GEMINI_MODEL or "gemini-2.5-flash-lite"
        fallback_models = [
            configured_model,
            # 2.5 family
            "gemini-2.5-flash",
            "gemini-2.5-flash-latest",
            "gemini-2.5-flash-lite",
            # 2.0 family
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            # 1.5 family
            "gemini-1.5-flash",
            "gemini-1.5-flash-latest",
            "gemini-1.5-flash-8b",
            "gemini-1.5-pro",
        ]
        if not api_key:
            return None
        import anyio, json
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
        except Exception as e:
            logging.getLogger(__name__).exception("Gemini SDK init failed: %s", e)
            return None

        async def _try_model(name: str) -> str | None:
            try:
                generation_config = {"temperature": 0.6, "response_mime_type": "text/plain"}
                safety_settings = None
                try:
                    # Relax safety blocks to minimize empty responses for benign content
                    from google.generativeai.types import HarmCategory, HarmBlockThreshold
                    safety_settings = {
                        HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                        HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                        HarmCategory.HARM_CATEGORY_SEXUAL: HarmBlockThreshold.BLOCK_NONE,
                        HarmCategory.HARM_CATEGORY_DANGEROUS: HarmBlockThreshold.BLOCK_NONE,
                    }
                except Exception:
                    safety_settings = None
                model = genai.GenerativeModel(
                    name,
                    system_instruction=(
                        "You are an expert career coach. Write a concise, professional cover letter tailored to the job. "
                        "Keep it truthful to the resume. Use a friendly, confident tone. 200-350 words. Return ONLY plain text."
                    ),
                )
                # Ensure pydantic dates are JSON-serializable
                resume_json = json.dumps(resume.model_dump(mode='json'), ensure_ascii=False)
                prompt = (
                    f"Company: {company or ''}\n"
                    f"Position: {position or ''}\n\n"
                    f"Job Description:\n{job_description or ''}\n\n"
                    f"Resume JSON:\n{resume_json}\n\n"
                    "Write the cover letter now."
                )
                # First attempt: message-style call
                messages = [{"role": "user", "parts": [prompt]}]
                response = await anyio.to_thread.run_sync(
                    lambda: model.generate_content(
                        messages,
                        generation_config=generation_config,
                        safety_settings=safety_settings,
                    )
                )
                text = getattr(response, 'text', None)
                if not text:
                    # Second attempt: plain prompt signature
                    try:
                        response2 = await anyio.to_thread.run_sync(
                            lambda: model.generate_content(
                                prompt,
                                generation_config=generation_config,
                                safety_settings=safety_settings,
                            )
                        )
                        text = getattr(response2, 'text', None) or text
                    except Exception:
                        pass
                if not text:
                    try:
                        cands = getattr(response, 'candidates', None) or []
                        parts = []
                        for c in cands:
                            content = getattr(c, 'content', None)
                            if not content:
                                continue
                            for p in getattr(content, 'parts', []) or []:
                                t = getattr(p, 'text', None)
                                if t:
                                    parts.append(t)
                        text = "\n".join(parts).strip() if parts else None
                    except Exception:
                        text = None
                # Log finish reasons if available to aid debugging when text is empty
                if not text:
                    try:
                        frs = []
                        for c in getattr(response, 'candidates', []) or []:
                            fr = getattr(c, 'finish_reason', None)
                            if fr: frs.append(str(fr))
                        if frs:
                            logging.getLogger(__name__).warning("Gemini finish reasons for model %s: %s", name, ", ".join(frs))
                    except Exception:
                        pass
                out = text.strip() if text and isinstance(text, str) and text.strip() else None
                if out:
                    logging.getLogger(__name__).info("Gemini generated cover letter with model %s (%d chars)", name, len(out))
                return out
            except Exception as e:
                logging.getLogger(__name__).warning("Gemini generation failed on model %s: %s", name, e)
                return None

        # Try models in order until one succeeds
        seen = set()
        for m in fallback_models:
            if not m or m in seen:
                continue
            seen.add(m)
            out = await _try_model(m)
            if out:
                return out
        return None

from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from backend.models.sql_resume_models import Resume
from backend.models.resumes import ResumeData
from backend.config.settings import settings
import anyio
import json
import logging


class InterviewService:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id

    async def load_resume(self, resume_id: int) -> ResumeData | None:
        res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return None
        return ResumeData.model_validate_json(row.data)

    @staticmethod
    async def generate_questions(resume: ResumeData, job_description: str, target_count: int = 100) -> list[str] | None:
        api_key = settings.GEMINI_API_KEY
        model_name = settings.GEMINI_MODEL or "gemini-2.5-flash-lite"
        if not api_key:
            return None
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            generation_config = {"response_mime_type": "application/json", "temperature": 0.2}
            model = genai.GenerativeModel(model_name, generation_config=generation_config)
            schema_hint = (
                "Return ONLY JSON with this schema: { questions: string[] }. "
                f"Include exactly {target_count} concise interview questions."
            )
            resume_json = json.dumps(resume.model_dump(mode='json'), ensure_ascii=False)
            prompt = (
                f"You are an experienced interviewer. Based on the candidate's resume and the job description, "
                f"produce a comprehensive set of interview questions to assess alignment. {schema_hint}\n\n"
                f"Job Description:\n{job_description or ''}\n\nResume JSON:\n{resume_json}"
            )
            resp = await anyio.to_thread.run_sync(lambda: model.generate_content(prompt))
            content = getattr(resp, 'text', None)
            if not content:
                return None
            parsed = json.loads(content)
            questions = [str(q) for q in (parsed.get('questions') or []) if str(q).strip()]
            # enforce target count by trimming or simple padding
            if len(questions) > target_count:
                questions = questions[:target_count]
            elif len(questions) < target_count and questions:
                fill = []
                i = 0
                while len(questions) + len(fill) < target_count and i < len(questions):
                    fill.append(questions[i])
                    i += 1
                questions += fill[: max(0, target_count - len(questions))]
            return questions
        except Exception as e:
            logging.getLogger(__name__).warning("Interview questions generation failed: %s", e)
            return None

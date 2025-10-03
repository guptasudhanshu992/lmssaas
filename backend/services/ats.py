from __future__ import annotations
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.ats import ATSScoreData
from backend.models.resumes import ResumeData
from backend.models.sql_resume_models import ATSScore, Resume
from backend.config.settings import settings
import logging
import json
import anyio


class ATSService:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id

    async def _persist(self, score: int, data: ATSScoreData, source: str, resume_id: Optional[int] = None, filename: Optional[str] = None) -> int:
        row = ATSScore(
            user_id=self.user_id,
            resume_id=resume_id,
            filename=filename,
            source=source,
            score=score,
            data=data.model_dump_json(),
        )
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return row.id

    @staticmethod
    async def _score_with_gemini(text_resume: str, job_description: Optional[str]) -> ATSScoreData | None:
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
                "Return ONLY JSON with this schema: { score: number 0-100, breakdown: { keywords: number, formatting: number, contact: number, "
                "experience_alignment: number, skills_alignment: number }, summary: string, recommendations: string[] }"
            )
            prompt = (
                f"You are an ATS evaluator. Score how well the resume aligns with the job. {schema_hint}.\n"
                f"Job Description:\n{job_description or ''}\n\nResume Text:\n{text_resume}"
            )
            resp = await anyio.to_thread.run_sync(lambda: model.generate_content(prompt))
            content = getattr(resp, 'text', None)
            if not content:
                return None
            parsed = json.loads(content)
            # clamp score and normalize fields
            score = int(max(0, min(100, round(float(parsed.get('score', 0))))))
            breakdown = parsed.get('breakdown') or {}
            from backend.models.ats import ATSBreakdown, ATSScoreData
            data = ATSScoreData(
                score=score,
                breakdown=ATSBreakdown(
                    keywords=int(breakdown.get('keywords', 0) or 0),
                    formatting=int(breakdown.get('formatting', 0) or 0),
                    contact=int(breakdown.get('contact', 0) or 0),
                    experience_alignment=int(breakdown.get('experience_alignment', 0) or 0),
                    skills_alignment=int(breakdown.get('skills_alignment', 0) or 0),
                ),
                summary=str(parsed.get('summary') or ''),
                recommendations=[str(x) for x in (parsed.get('recommendations') or [])][:10],
            )
            return data
        except Exception as e:
            logging.getLogger(__name__).warning("ATS scoring via Gemini failed: %s", e)
            return None

    async def score_existing_resume(self, resume_id: int, job_description: Optional[str]) -> Optional[int]:
        res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return None
        resume = ResumeData.model_validate_json(row.data)
        # stringify resume
        resume_json = json.dumps(resume.model_dump(mode='json'), ensure_ascii=False)
        ats = await self._score_with_gemini(resume_json, job_description)
        if not ats:
            return None
        return await self._persist(score=ats.score, data=ats, source='existing', resume_id=resume_id, filename=None)

    async def score_uploaded_text(self, text_resume: str, filename: Optional[str], job_description: Optional[str]) -> Optional[int]:
        ats = await self._score_with_gemini(text_resume, job_description)
        if not ats:
            return None
        return await self._persist(score=ats.score, data=ats, source='uploaded', resume_id=None, filename=filename or None)

    async def get(self, ats_id: int) -> Optional[dict]:
        res = await self.db.execute(select(ATSScore).where(ATSScore.id == ats_id, ATSScore.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return None
        return {
            "id": row.id,
            "user_id": row.user_id,
            "resume_id": row.resume_id,
            "filename": row.filename,
            "source": row.source,
            "score": row.score,
            "data": json.loads(row.data),
            "created_at": row.created_at.isoformat() if getattr(row, 'created_at', None) else None,
        }

    async def list(self) -> list[dict]:
        res = await self.db.execute(select(ATSScore).where(ATSScore.user_id == self.user_id))
        rows = res.scalars().all()
        out = []
        for r in rows:
            out.append({
                "id": r.id,
                "user_id": r.user_id,
                "resume_id": r.resume_id,
                "filename": r.filename,
                "source": r.source,
                "score": r.score,
                "data": json.loads(r.data),
                "created_at": r.created_at.isoformat() if getattr(r, 'created_at', None) else None,
            })
        return out

    async def delete(self, ats_id: int) -> bool:
        res = await self.db.execute(select(ATSScore).where(ATSScore.id == ats_id, ATSScore.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return False
        await self.db.delete(row)
        await self.db.commit()
        return True

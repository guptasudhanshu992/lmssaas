from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.resumes import ResumeData
from backend.models.sql_resume_models import ResumeDraft, Resume
import json
from typing import Optional

class ResumeService:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id

    async def save_draft(self, data: ResumeData, draft_id: Optional[int] = None) -> int:
        payload = data.model_dump_json()
        if draft_id:
            res = await self.db.execute(select(ResumeDraft).where(ResumeDraft.id == draft_id, ResumeDraft.user_id == self.user_id))
            draft = res.scalar_one_or_none()
            if draft:
                draft.data = payload
                await self.db.commit()
                return draft.id
        draft = ResumeDraft(user_id=self.user_id, data=payload)
        self.db.add(draft)
        await self.db.commit()
        await self.db.refresh(draft)
        return draft.id

    async def get_draft(self, draft_id: int) -> Optional[ResumeData]:
        res = await self.db.execute(select(ResumeDraft).where(ResumeDraft.id == draft_id, ResumeDraft.user_id == self.user_id))
        draft = res.scalar_one_or_none()
        if not draft:
            return None
        return ResumeData.model_validate_json(draft.data)

    async def submit(self, data: ResumeData, resume_id: Optional[int] = None) -> int:
        payload = data.model_dump_json()
        if resume_id:
            res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
            row = res.scalar_one_or_none()
            if row:
                row.data = payload
                row.status = 'submitted'
                await self.db.commit()
                return row.id
        row = Resume(user_id=self.user_id, data=payload, status='submitted')
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return row.id

    async def get_resume(self, resume_id: int) -> Optional[ResumeData]:
        res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return None
        return ResumeData.model_validate_json(row.data)

    async def list_resumes(self):
        res = await self.db.execute(select(Resume).where(Resume.user_id == self.user_id))
        rows = res.scalars().all()
        out = []
        for r in rows:
            try:
                data = ResumeData.model_validate_json(r.data)
            except Exception:
                data = ResumeData()
            out.append({"id": r.id, "status": r.status, "data": data, "created_at": r.created_at.isoformat() if getattr(r, 'created_at', None) else None})
        return out

    async def delete_resume(self, resume_id: int) -> bool:
        res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return False
        await self.db.delete(row)
        await self.db.commit()
        return True

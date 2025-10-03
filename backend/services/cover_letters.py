from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from backend.models.cover_letters import CoverLetterData
from backend.models.sql_resume_models import CoverLetter


class CoverLetterService:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id

    async def submit(self, data: CoverLetterData, cl_id: Optional[int] = None) -> int:
        payload = data.model_dump_json()
        if cl_id:
            res = await self.db.execute(select(CoverLetter).where(CoverLetter.id == cl_id, CoverLetter.user_id == self.user_id))
            row = res.scalar_one_or_none()
            if row:
                row.data = payload
                row.status = 'submitted'
                await self.db.commit()
                return row.id
        row = CoverLetter(user_id=self.user_id, data=payload, status='submitted')
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return row.id

    async def get(self, cl_id: int) -> Optional[CoverLetterData]:
        res = await self.db.execute(select(CoverLetter).where(CoverLetter.id == cl_id, CoverLetter.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return None
        return CoverLetterData.model_validate_json(row.data)

    async def list(self):
        res = await self.db.execute(select(CoverLetter).where(CoverLetter.user_id == self.user_id))
        rows = res.scalars().all()
        out = []
        for r in rows:
            try:
                data = CoverLetterData.model_validate_json(r.data)
            except Exception:
                data = CoverLetterData()
            out.append({"id": r.id, "status": r.status, "data": data, "created_at": r.created_at.isoformat() if getattr(r, 'created_at', None) else None})
        return out

    async def delete(self, cl_id: int) -> bool:
        res = await self.db.execute(select(CoverLetter).where(CoverLetter.id == cl_id, CoverLetter.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return False
        await self.db.delete(row)
        await self.db.commit()
        return True

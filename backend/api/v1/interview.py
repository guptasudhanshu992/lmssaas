from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db import get_db
from backend.models.interview import InterviewPrepRequest, InterviewPrepResponse
from backend.services.interview import InterviewService

router = APIRouter()


async def get_current_user_id(request: Request) -> int:
    user = getattr(request.state, 'user', None)
    if not user:
        raise HTTPException(status_code=401, detail='Unauthorized')
    return int(user.get('uid'))


@router.post('/generate', response_model=InterviewPrepResponse)
async def generate(req: InterviewPrepRequest, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = InterviewService(db, uid)
    resume = await svc.load_resume(req.resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail='Resume not found')
    questions = await svc.generate_questions(resume, req.job_description or '', target_count=100)
    if not questions:
        raise HTTPException(status_code=502, detail='Failed to generate interview questions')
    return InterviewPrepResponse(count=len(questions), questions=questions)

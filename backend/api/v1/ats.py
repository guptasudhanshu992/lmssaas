from __future__ import annotations
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from backend.db import get_db
from backend.services.ats import ATSService
from backend.models.ats import ScoreResumeRequest, ATSEvaluationResponse


router = APIRouter()


async def get_current_user_id(request: Request) -> int:
    user = getattr(request.state, 'user', None)
    if not user:
        raise HTTPException(status_code=401, detail='Unauthorized')
    return int(user.get('uid'))


@router.post('/score/upload', response_model=ATSEvaluationResponse)
async def score_upload(job_description: Optional[str] = None, file: UploadFile = File(...), db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    content = await file.read()
    # Try to decode text (PDF/DOCX parsing could be added later or reuse ResumeParser extraction)
    try:
        text_resume = content.decode('utf-8', errors='ignore')
    except Exception:
        text_resume = ''
    svc = ATSService(db, uid)
    ats_id = await svc.score_uploaded_text(text_resume, filename=file.filename, job_description=job_description)
    if not ats_id:
        raise HTTPException(status_code=502, detail='ATS scoring failed')
    item = await svc.get(ats_id)
    return ATSEvaluationResponse(**item)


@router.post('/score/existing', response_model=ATSEvaluationResponse)
async def score_existing(req: ScoreResumeRequest, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ATSService(db, uid)
    ats_id = await svc.score_existing_resume(req.resume_id, job_description=req.job_description)
    if not ats_id:
        raise HTTPException(status_code=502, detail='ATS scoring failed')
    item = await svc.get(ats_id)
    return ATSEvaluationResponse(**item)


@router.get('/', response_model=List[ATSEvaluationResponse])
async def list_scores(db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ATSService(db, uid)
    items = await svc.list()
    return [ATSEvaluationResponse(**it) for it in items]


@router.get('/{id}', response_model=ATSEvaluationResponse)
async def get_score(id: int, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ATSService(db, uid)
    item = await svc.get(id)
    if not item:
        raise HTTPException(status_code=404, detail='ATS score not found')
    return ATSEvaluationResponse(**item)


@router.delete('/{id}', status_code=204)
async def delete_score(id: int, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ATSService(db, uid)
    ok = await svc.delete(id)
    if not ok:
        raise HTTPException(status_code=404, detail='ATS score not found')
    return

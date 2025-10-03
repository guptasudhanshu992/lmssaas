from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Request
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db import get_db
from backend.services.cover_letters import CoverLetterService
from backend.services.resumes import ResumeService
from backend.services.resume_parser import ResumeParser
from backend.models.cover_letters import GenerateRequest, GenerateResponse, SubmitRequest, CoverLetterResponse
from backend.models.resumes import ResumeData
from sqlalchemy import select
from backend.models.sql_resume_models import Resume

router = APIRouter()


async def get_current_user_id(request: Request) -> int:
    user = getattr(request.state, 'user', None)
    if not user:
        raise HTTPException(status_code=401, detail='Unauthorized')
    return int(user.get('uid'))


@router.post('/generate', response_model=GenerateResponse)
async def generate_letter(req: GenerateRequest, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    # Load resume data
    svc_r = ResumeService(db, uid)
    res = await db.execute(select(Resume).where(Resume.id == req.resume_id, Resume.user_id == uid))
    row = res.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail='Resume not found')
    resume = ResumeData.model_validate_json(row.data)
    text = await ResumeParser.generate_cover_letter(resume, req.company, req.position, req.job_description)
    if not text or not text.strip():
        # Propagate a clear error to the client so UI can display a helpful message
        raise HTTPException(status_code=502, detail='Cover letter generation failed')
    return GenerateResponse(letter_text=text.strip())


@router.post('/submit', response_model=CoverLetterResponse)
async def submit(req: SubmitRequest, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = CoverLetterService(db, uid)
    cl_id = await svc.submit(req.data, cl_id=req.id)
    # fetch created row for timestamps
    rows = await svc.list()
    row = next((r for r in rows if r['id'] == cl_id), None)
    return CoverLetterResponse(id=cl_id, user_id=uid, status=row['status'] if row else 'submitted', data=req.data, created_at=row.get('created_at') if row else None)


@router.get('/', response_model=List[CoverLetterResponse])
async def list_coverletters(db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = CoverLetterService(db, uid)
    rows = await svc.list()
    return [CoverLetterResponse(id=r['id'], user_id=uid, status=r['status'], data=r['data'], created_at=r.get('created_at')) for r in rows]


@router.get('/{id}', response_model=CoverLetterResponse)
async def get_coverletter(id: int, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = CoverLetterService(db, uid)
    data = await svc.get(id)
    if not data:
        raise HTTPException(status_code=404, detail='Cover letter not found')
    rows = await svc.list()
    row = next((r for r in rows if r['id'] == id), None)
    return CoverLetterResponse(id=id, user_id=uid, status=row['status'] if row else 'submitted', data=data, created_at=row.get('created_at') if row else None)


@router.delete('/{id}', status_code=204)
async def delete_coverletter(id: int, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = CoverLetterService(db, uid)
    ok = await svc.delete(id)
    if not ok:
        raise HTTPException(status_code=404, detail='Cover letter not found')
    return

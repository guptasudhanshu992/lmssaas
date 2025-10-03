from __future__ import annotations
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status, Request
from typing import Optional
from backend.models.resumes import ImportResponse, ResumeData, SaveDraftRequest, SaveDraftResponse, SubmitRequest, ResumeResponse, TargetRequest, ExportRequest
from backend.db import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from backend.services.resumes import ResumeService
from backend.services.resume_parser import ResumeParser
from starlette.background import BackgroundTask
from typing import List

router = APIRouter()


# Helper to get user id from access token payload
async def get_current_user_id(request: Request) -> int:
    user = getattr(request.state, 'user', None)
    if not user:
        raise HTTPException(status_code=401, detail='Unauthorized')
    return int(user.get('uid'))


@router.post('/import', response_model=ImportResponse)
async def import_resume(file: UploadFile = File(...)):
    content = await file.read()
    data = await ResumeParser.parse(content, file.filename or '')
    return ImportResponse(data=data)


@router.post('/save-draft', response_model=SaveDraftResponse)
async def save_draft(req: SaveDraftRequest, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ResumeService(db, uid)
    draft_id = await svc.save_draft(req.data, draft_id=req.id)
    return SaveDraftResponse(id=draft_id)


@router.get('/draft/{id}', response_model=ImportResponse)
async def get_draft(id: int, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ResumeService(db, uid)
    data = await svc.get_draft(id)
    if not data:
        raise HTTPException(status_code=404, detail='Draft not found')
    return ImportResponse(data=data)


@router.post('/submit', response_model=SaveDraftResponse)
async def submit(req: SubmitRequest, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ResumeService(db, uid)
    rid = await svc.submit(req.data, resume_id=req.id)
    return SaveDraftResponse(id=rid)


# New: list and delete resumes
@router.get('/', response_model=List[ResumeResponse])
async def list_resumes(db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ResumeService(db, uid)
    rows = await svc.list_resumes()
    return [ResumeResponse(id=r["id"], user_id=uid, status=r["status"], data=r["data"], created_at=r.get("created_at")) for r in rows]


@router.delete('/{id}', status_code=204)
async def delete_resume(id: int, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ResumeService(db, uid)
    ok = await svc.delete_resume(id)
    if not ok:
        raise HTTPException(status_code=404, detail='Resume not found')
    return


@router.post('/targeted', response_model=ImportResponse)
async def create_targeted(req: TargetRequest):
    updated = await ResumeParser.tailor_with_llm(req.data, req.job_description)
    return ImportResponse(data=updated or req.data)

# --- Resume Templates & Export ---
@router.get('/templates', response_model=list[dict])
async def list_templates():
    # 5 templates ids with names and preview urls
    templates = [
        {"id": "classic", "name": "Classic", "preview": "/static/images/templates/classic.svg"},
        {"id": "modern", "name": "Modern", "preview": "/static/images/templates/modern.svg"},
        {"id": "elegant", "name": "Elegant", "preview": "/static/images/templates/elegant.svg"},
        {"id": "compact", "name": "Compact", "preview": "/static/images/templates/compact.svg"},
        {"id": "bold", "name": "Bold", "preview": "/static/images/templates/bold.svg"},
    ]
    return templates

@router.post('/export')
async def export_resume(req: ExportRequest, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    from backend.services.resumes import ExportService
    svc = ExportService()
    try:
        content, filename, media_type = await svc.render(req.template_id, req.format, req.data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    from fastapi.responses import StreamingResponse
    return StreamingResponse(iter([content]), media_type=media_type, headers={
        'Content-Disposition': f'attachment; filename="{filename}"'
    })


@router.get('/{id}', response_model=ResumeResponse)
async def get_resume(id: int, db: AsyncSession = Depends(get_db), uid: int = Depends(get_current_user_id)):
    svc = ResumeService(db, uid)
    data = await svc.get_resume(id)
    if not data:
        raise HTTPException(status_code=404, detail='Resume not found')
    # Fetch timestamp from DB again for response
    # Minimal query reuse from service to avoid broad changes
    from sqlalchemy import select
    from backend.models.sql_resume_models import Resume
    row = (await db.execute(select(Resume).where(Resume.id == id, Resume.user_id == uid))).scalar_one_or_none()
    created_at = row.created_at.isoformat() if row and getattr(row, 'created_at', None) else None
    return ResumeResponse(id=id, user_id=uid, status=row.status if row else 'submitted', data=data, created_at=created_at)

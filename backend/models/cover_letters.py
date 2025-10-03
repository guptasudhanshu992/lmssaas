from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field
from backend.models.resumes import ResumeData


class CoverLetterData(BaseModel):
    company: str = ""
    position: str = ""
    job_description: str = ""
    resume_id: Optional[int] = None
    letter_text: str = ""


class GenerateRequest(BaseModel):
    resume_id: int
    company: str
    position: str
    job_description: str


class GenerateResponse(BaseModel):
    letter_text: str


class SubmitRequest(BaseModel):
    id: Optional[int] = None
    data: CoverLetterData


class CoverLetterResponse(BaseModel):
    id: int
    user_id: int
    status: str
    data: CoverLetterData
    created_at: Optional[str] = None

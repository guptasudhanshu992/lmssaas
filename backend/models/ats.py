from __future__ import annotations
from typing import Optional, Dict, List, Any
from pydantic import BaseModel, Field


class ATSBreakdown(BaseModel):
    keywords: int = 0
    formatting: int = 0
    contact: int = 0
    experience_alignment: int = 0
    skills_alignment: int = 0


class ATSScoreData(BaseModel):
    score: int = Field(0, ge=0, le=100)
    breakdown: ATSBreakdown = Field(default_factory=ATSBreakdown)
    summary: str = ""
    recommendations: List[str] = Field(default_factory=list)


class ScoreResumeRequest(BaseModel):
    resume_id: int
    job_description: Optional[str] = None


class ScoreUploadResponse(BaseModel):
    id: int
    user_id: int
    score: int
    data: ATSScoreData
    resume_id: Optional[int] = None
    filename: Optional[str] = None
    source: str = "uploaded"
    created_at: Optional[str] = None


class ATSEvaluationResponse(BaseModel):
    id: int
    user_id: int
    score: int
    data: ATSScoreData
    resume_id: Optional[int] = None
    filename: Optional[str] = None
    source: str
    created_at: Optional[str] = None

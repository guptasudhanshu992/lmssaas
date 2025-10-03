from __future__ import annotations
from typing import List, Optional
from pydantic import BaseModel, Field


class InterviewPrepRequest(BaseModel):
    resume_id: int = Field(..., ge=1)
    job_description: str = ""


class InterviewPrepResponse(BaseModel):
    count: int
    questions: List[str]

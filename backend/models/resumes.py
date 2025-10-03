from __future__ import annotations
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from datetime import date

class PersonalInfo(BaseModel):
    full_name: str = ""
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None

class EducationEntry(BaseModel):
    level: str = "Other"  # Degree/Diploma/10th/12th/Other
    institution: Optional[str] = None  # College/School name
    specialization: Optional[str] = None
    score: Optional[str] = None  # Percentage/CGPA
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    current: bool = False

class ExperienceEntry(BaseModel):
    company: str = ""
    title: str = ""
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    current: bool = False
    responsibilities: Optional[str] = None
    achievements: Optional[str] = None

class Skills(BaseModel):
    technical: List[str] = Field(default_factory=list)
    non_technical: List[str] = Field(default_factory=list)

class CustomSection(BaseModel):
    name: str
    items: List[str] = Field(default_factory=list)

class ResumeData(BaseModel):
    personal_info: PersonalInfo = PersonalInfo()
    education: List[EducationEntry] = Field(default_factory=list)
    experience: List[ExperienceEntry] = Field(default_factory=list)
    skills: Skills = Skills()
    custom_sections: List[CustomSection] = Field(default_factory=list)

class ImportResponse(BaseModel):
    data: ResumeData

class SaveDraftRequest(BaseModel):
    id: Optional[int] = None
    data: ResumeData

class SaveDraftResponse(BaseModel):
    id: int

class SubmitRequest(BaseModel):
    id: Optional[int] = None
    data: ResumeData

class ResumeResponse(BaseModel):
    id: int
    user_id: int
    status: str
    data: ResumeData
    created_at: Optional[str] = None

class TargetRequest(BaseModel):
    data: ResumeData
    job_description: str

class ExportRequest(BaseModel):
    template_id: str
    format: str  # 'docx' | 'pdf'
    data: ResumeData

from __future__ import annotations
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
from backend.config.settings import settings
from typing import AsyncGenerator

Base = declarative_base()
engine = create_async_engine(settings.DATABASE_URL, future=True, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session

async def init_db() -> None:
    from backend.models.sql_models import User, RefreshToken, EmailToken  # noqa
    from backend.models.sql_resume_models import ResumeDraft, Resume  # noqa
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

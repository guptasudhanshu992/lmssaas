from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.resumes import ResumeData
from backend.models.sql_resume_models import ResumeDraft, Resume
import json
from typing import Optional
from typing import Tuple
from jinja2 import Environment, FileSystemLoader, select_autoescape
from docx import Document
import io
try:
    from weasyprint import HTML
    WEASY=True
except Exception:
    WEASY=False

class ResumeService:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id

    async def save_draft(self, data: ResumeData, draft_id: Optional[int] = None) -> int:
        payload = data.model_dump_json()
        if draft_id:
            res = await self.db.execute(select(ResumeDraft).where(ResumeDraft.id == draft_id, ResumeDraft.user_id == self.user_id))
            draft = res.scalar_one_or_none()
            if draft:
                draft.data = payload
                await self.db.commit()
                return draft.id
        draft = ResumeDraft(user_id=self.user_id, data=payload)
        self.db.add(draft)
        await self.db.commit()
        await self.db.refresh(draft)
        return draft.id

    async def get_draft(self, draft_id: int) -> Optional[ResumeData]:
        res = await self.db.execute(select(ResumeDraft).where(ResumeDraft.id == draft_id, ResumeDraft.user_id == self.user_id))
        draft = res.scalar_one_or_none()
        if not draft:
            return None
        return ResumeData.model_validate_json(draft.data)

    async def submit(self, data: ResumeData, resume_id: Optional[int] = None) -> int:
        payload = data.model_dump_json()
        if resume_id:
            res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
            row = res.scalar_one_or_none()
            if row:
                row.data = payload
                row.status = 'submitted'
                await self.db.commit()
                return row.id
        row = Resume(user_id=self.user_id, data=payload, status='submitted')
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return row.id

    async def get_resume(self, resume_id: int) -> Optional[ResumeData]:
        res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return None
        return ResumeData.model_validate_json(row.data)

    async def list_resumes(self):
        res = await self.db.execute(select(Resume).where(Resume.user_id == self.user_id))
        rows = res.scalars().all()
        out = []
        for r in rows:
            try:
                data = ResumeData.model_validate_json(r.data)
            except Exception:
                data = ResumeData()
            out.append({"id": r.id, "status": r.status, "data": data, "created_at": r.created_at.isoformat() if getattr(r, 'created_at', None) else None})
        return out

    async def delete_resume(self, resume_id: int) -> bool:
        res = await self.db.execute(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id))
        row = res.scalar_one_or_none()
        if not row:
            return False
        await self.db.delete(row)
        await self.db.commit()
        return True


class ExportService:
    def __init__(self) -> None:
        self.env = Environment(
            loader=FileSystemLoader('frontend/templates/resume_templates'),
            autoescape=select_autoescape(['html', 'xml'])
        )

    async def render(self, template_id: str, fmt: str, data: ResumeData) -> Tuple[bytes, str, str]:
        fmt = fmt.lower().strip()
        if fmt not in {"docx", "pdf"}:
            raise ValueError("Unsupported format")
        template_name = f"{template_id}.html"
        try:
            template = self.env.get_template(template_name)
        except Exception:
            raise ValueError("Unknown template id")
        html = template.render(data=data.model_dump())
        if fmt == 'docx':
            # Semantics-aware HTML -> DOCX for ATS friendliness
            doc = Document()
            try:
                from bs4 import BeautifulSoup  # type: ignore
                soup = BeautifulSoup(html, 'html.parser')
                def add_text(txt: str, style: str | None = None):
                    if not txt or not txt.strip():
                        return
                    if style:
                        doc.add_paragraph(txt.strip(), style=style)
                    else:
                        doc.add_paragraph(txt.strip())
                # Name/title in H1 if present
                h1s = soup.find_all('h1')
                for h in h1s:
                    add_text(h.get_text(strip=True), style='Title')
                # Process sections in order: h2 headings with following content
                for node in soup.body.descendants if soup.body else soup.descendants:
                    if getattr(node, 'name', None) == 'h2':
                        add_text(node.get_text(strip=True), style='Heading 2')
                    elif getattr(node, 'name', None) in ('p', 'div'):
                        txt = node.get_text(' ', strip=True)
                        add_text(txt)
                    elif getattr(node, 'name', None) in ('ul', 'ol'):
                        for li in node.find_all('li', recursive=False):
                            p = doc.add_paragraph(li.get_text(' ', strip=True))
                            p.style = 'List Bullet'
                # Ensure at least some content exists
                if not doc.paragraphs:
                    add_text(soup.get_text('\n', strip=True))
            except Exception:
                # Fallback: naive strip of HTML tags
                import re
                plain = re.sub(r'<[^>]+>', '', html)
                for line in (l for l in plain.splitlines() if l.strip()):
                    doc.add_paragraph(line.strip())
            buf = io.BytesIO()
            doc.save(buf)
            content = buf.getvalue()
            return content, f"resume_{template_id}.docx", 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        else:
            if not WEASY:
                # Fallback PDF using reportlab if WeasyPrint is unavailable
                try:
                    from reportlab.lib.pagesizes import LETTER
                    from reportlab.pdfgen import canvas
                except Exception as e:
                    raise ValueError("PDF export requires WeasyPrint or reportlab to be installed.") from e
                # Convert HTML to plain text with basic structure so we don't print HTML tags
                text_lines = []
                try:
                    from bs4 import BeautifulSoup  # type: ignore
                    soup = BeautifulSoup(html, 'html.parser')
                    # Add bullet prefix for list items
                    for li in soup.find_all('li'):
                        li.insert_before('\n• ')
                    plain = soup.get_text('\n')
                    text_lines = [line.rstrip() for line in plain.splitlines() if line.strip()]
                except Exception:
                    import re
                    plain = re.sub(r'<[^>]+>', '', html)
                    text_lines = [line.strip() for line in plain.splitlines() if line.strip()]
                packet = io.BytesIO()
                c = canvas.Canvas(packet, pagesize=LETTER)
                y=760
                for line in text_lines:
                    c.drawString(40, y, line[:100])
                    y -= 14
                    if y < 40:
                        c.showPage(); y=760
                c.save()
                content = packet.getvalue()
            else:
                content = HTML(string=html, base_url='.').write_pdf()
            return content, f"resume_{template_id}.pdf", 'application/pdf'

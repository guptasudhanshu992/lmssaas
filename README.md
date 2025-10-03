# LMS SaaS Auth Module

A FastAPI-based authentication module with role and subscription access control, email verification, and refresh-token rotation. Frontend uses Bootstrap 5 + Vanilla JS.

## Features
- Email/password signup & login
- JWT access tokens + HttpOnly refresh cookies (rotation + revocation)
- Email verification, forgot/reset password (async tasks)
- Role-based (Admin, User, Moderator) and subscription-based (Free, Premium, Enterprise) guards
- Middleware: logging, security headers, auth context
- Frontend templates + JS with auto-refresh logic

## Requirements
- Python 3.11+
- Node not required (Vanilla JS)
- Database: SQLite by default; switchable to PostgreSQL/MySQL by setting `DATABASE_URL`

## Setup (Windows PowerShell)

```powershell
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install fastapi uvicorn[standard] jinja2 pydantic-settings python-jose[cryptography] passlib[bcrypt] sqlalchemy aiosqlite
```

Optional for PostgreSQL/MySQL:
```powershell
pip install asyncpg  # PostgreSQL
pip install aiomysql  # MySQL
```

Environment:
```powershell
Copy-Item .env.example .env -ErrorAction SilentlyContinue
```

Run:
```powershell
uvicorn backend.main:app --reload
```

Visit http://127.0.0.1:8000/

## Notes
- Configure SMTP in `.env` to enable real email sending.
- This is a modular starter; expand OAuth provider integrations in `backend/api/v1/auth.py` and `backend/services/auth.py`.
- For production, set `SECRET_KEY`, secure CORS origins, HTTPS, and cookie flags.
	- Set `COOKIE_SECURE=true` and consider `COOKIE_SAMESITE=lax` or `none` behind HTTPS.
	- Configure OAuth env vars (GOOGLE_*, FACEBOOK_*, GITHUB_*, LINKEDIN_*) and implement the stubs.

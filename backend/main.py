from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.cors import CORSMiddleware
from backend.api.v1.auth import router as auth_router
from backend.api.v1.resumes import router as resumes_router
from backend.api.v1.coverletters import router as coverletters_router
from backend.api.v1.ats import router as ats_router
from backend.api.v1.interview import router as interview_router
from backend.middlewares.logging import RequestLoggingMiddleware
from backend.middlewares.security import SecurityHeadersMiddleware
from backend.middlewares.errors import ErrorHandlingMiddleware
from backend.middlewares.csrf import CSRFMiddleware
from backend.middlewares.auth_context import AuthContextMiddleware
from backend.db import init_db
from starlette.middleware.sessions import SessionMiddleware
from backend.config.settings import settings

app = FastAPI(title="LMS SaaS Auth")

# Static and templates
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")
templates = Jinja2Templates(directory="frontend/templates")

# CORS (configure as needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost", "http://127.0.0.1", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom middlewares
app.add_middleware(ErrorHandlingMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(CSRFMiddleware)
app.add_middleware(AuthContextMiddleware)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)

# Routers
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(resumes_router, prefix="/api/v1/resumes", tags=["resumes"])
app.include_router(coverletters_router, prefix="/api/v1/coverletters", tags=["coverletters"])
app.include_router(ats_router, prefix="/api/v1/ats", tags=["ats"])
app.include_router(interview_router, prefix="/api/v1/interview", tags=["interview"])

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request):
    return templates.TemplateResponse("signup.html", {"request": request})

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/resumes/new/", response_class=HTMLResponse)
async def resumes_new_page(request: Request):
    return templates.TemplateResponse("resumes_new.html", {"request": request})

@app.get("/resumes/", response_class=HTMLResponse)
async def resumes_list_page(request: Request):
    return templates.TemplateResponse("resumes_list.html", {"request": request})

@app.get("/cover-letters/new", response_class=HTMLResponse)
async def coverletters_new_page(request: Request):
    return templates.TemplateResponse("coverletters_new.html", {"request": request})

@app.get("/cover-letters", response_class=HTMLResponse)
async def coverletters_list_page(request: Request):
    return templates.TemplateResponse("coverletters_list.html", {"request": request})

@app.get("/ats-score/rescore", response_class=HTMLResponse)
async def ats_rescore_page(request: Request):
    return templates.TemplateResponse("ats_score_new.html", {"request": request})

@app.get("/ats-score", response_class=HTMLResponse)
async def ats_scores_list_page(request: Request):
    return templates.TemplateResponse("ats_scores_list.html", {"request": request})

@app.get("/interview-prep", response_class=HTMLResponse)
async def interview_prep_page(request: Request):
    return templates.TemplateResponse("interview_prep.html", {"request": request})

@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.on_event("startup")
async def on_startup():
    await init_db()

@app.get("/about", response_class=HTMLResponse)
async def about_page(request: Request):
    return templates.TemplateResponse("about.html", {"request": request})

@app.get("/blog", response_class=HTMLResponse)
async def blog_page(request: Request):
    return templates.TemplateResponse("blog.html", {"request": request})

@app.get("/pricing", response_class=HTMLResponse)
async def pricing_page(request: Request):
    return templates.TemplateResponse("pricing.html", {"request": request})
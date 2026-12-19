from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.config import get_settings
from app.database import init_db
from app.routes import ai, auth, calls, dashboard, leads
from app.security import verify_session_token
from app.utils_time import now_ist
from seed import seed_database

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_database()
    yield


app = FastAPI(
    title="Finequs Smart Call List",
    description="Smart Telecaller Dashboard for Lending Lead Prioritisation & Call Logging",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.include_router(auth.router)
app.include_router(leads.router)
app.include_router(calls.router)
app.include_router(ai.router)
app.include_router(dashboard.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "finequs-smart-call-list"}


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    settings = get_settings()
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if verify_session_token(token):
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"title": "Sign In | Finequs"})


@app.get("/", response_class=HTMLResponse)
def dashboard_page(request: Request):
    settings = get_settings()
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not verify_session_token(token):
        return RedirectResponse(url="/login", status_code=302)

    now = now_ist()
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "title": "Smart Call List | Finequs",
            "current_date": now.strftime("%A, %d %b %Y"),
            "ai_mode": settings.AI_MODE,
        },
    )

import hashlib
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from rolefit.dependencies.ai import CurrentAIAccess
from rolefit.dependencies.auth import SessionCookie
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME, build_example
from rolefit.services.scoring import SKILL_WEIGHT, TEXT_WEIGHT

PACKAGE_DIR = Path(__file__).parent.parent
STATIC_DIR = PACKAGE_DIR / "static"

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")


def asset_url(name: str) -> str:
    # The content hash makes browsers fetch a file again whenever it changes.
    digest = hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()
    return f"/static/{name}?v={digest[:8]}"


templates.env.globals["asset"] = asset_url
templates.env.globals["example"] = build_example()


@router.get("/")
def home_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "home.html")


@router.get("/features")
def features_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "features.html")


@router.get("/how-it-works")
def how_it_works_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "how_it_works.html")


@router.get("/screen")
def screening_page(
    request: Request, ai_access: CurrentAIAccess, cookie: SessionCookie
) -> HTMLResponse:
    accounts, analyzer = request.app.state.accounts, ai_access.analyzer
    token = accounts.tokens.read(cookie) if accounts and analyzer and cookie else None
    page_data = {
        "sample": {"resume": SAMPLE_RESUME, "job": SAMPLE_JOB},
        "weights": {"skills": 100 * SKILL_WEIGHT, "text": 100 * TEXT_WEIGHT},
        "csrf_token": accounts.tokens.csrf_token(token.token_id) if token else None,
    }
    context = {
        "page_data": page_data,
        "ai_provider": analyzer.provider.name if analyzer else None,
    }
    headers = {"Cache-Control": "no-store"} if token else None
    return templates.TemplateResponse(request, "screen.html", context, headers=headers)


@router.get("/about")
def about_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "about.html")

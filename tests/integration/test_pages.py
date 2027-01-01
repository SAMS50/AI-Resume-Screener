import json
import re
from html.parser import HTMLParser
from urllib.parse import urldefrag

import pytest
from fastapi.testclient import TestClient

from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.main import app
from rolefit.routes.pages import STATIC_DIR
from rolefit.services.scoring import SKILL_WEIGHT, TEXT_WEIGHT

PAGES = ("/", "/features", "/how-it-works", "/screen", "/about")

client = TestClient(app)


class PageParser(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.urls: set[str] = set()
        self.ids: set[str] = set()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src"):
                self.urls.add(value)
            elif name == "id":
                self.ids.add(value)


@pytest.mark.parametrize("path", PAGES)
def test_every_internal_link_and_asset_resolves(path):
    page = client.get(path)
    assert page.status_code == 200

    for url in PageParser(page.text).urls:
        if url.startswith("https://"):
            continue
        target, fragment = urldefrag(url)
        response = client.get(target or path)
        assert response.status_code == 200, url
        if fragment:
            assert fragment in PageParser(response.text).ids, url


@pytest.mark.parametrize("path", PAGES[1:])
def test_navigation_marks_the_current_page(path):
    assert f'<a href="{path}" aria-current="page">' in client.get(path).text


def test_home_links_to_pages_instead_of_sections():
    urls = PageParser(client.get("/").text).urls

    assert {"/features", "/how-it-works", "/about", "/screen"} <= urls
    assert not any(url.startswith("/#") for url in urls)


@pytest.mark.parametrize("path", ["/features", "/how-it-works"])
def test_published_example_matches_the_api_result(path):
    fields = {"resume_text": SAMPLE_RESUME, "job_description": SAMPLE_JOB}
    result = client.post("/api/analyze/evidence", data=fields).json()

    page = client.get(path).text

    assert str(result["match_score"]) in page
    for skill in result["matched_skills"] + result["missing_skills"]:
        assert f">{skill}</li>" in page


def test_home_leads_to_the_workspace():
    assert '<a class="button large" href="/screen">' in client.get("/").text


def test_workspace_breakdown_uses_the_scoring_weights():
    page = client.get("/screen").text
    data = re.search(r'<script id="page-data"[^>]*>(.*?)</script>', page, re.S)

    assert json.loads(data.group(1))["weights"] == {
        "skills": 100 * SKILL_WEIGHT,
        "text": 100 * TEXT_WEIGHT,
    }


def test_workspace_calls_only_existing_endpoints():
    script = (STATIC_DIR / "screen.js").read_text(encoding="utf-8")
    called = set(re.findall(r'"(/api/[^"]+)"', script))

    assert called == {"/api/analyze/evidence", "/api/analyze/enhanced"}
    assert called <= set(app.openapi()["paths"])


def test_api_documentation_stays_available():
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/analyze/evidence", "/api/analyze/enhanced", "/health"} == set(paths)

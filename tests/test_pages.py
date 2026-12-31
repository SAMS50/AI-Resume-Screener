from html.parser import HTMLParser
from urllib.parse import urldefrag

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.sample import SAMPLE_JOB, SAMPLE_RESUME

PAGES = ("/", "/screen", "/about")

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


def test_landing_example_matches_the_api_result():
    fields = {"resume_text": SAMPLE_RESUME, "job_description": SAMPLE_JOB}
    result = client.post("/api/analyze", data=fields).json()

    page = client.get("/").text

    assert f"{result['match_score']}%" in page
    for skill in result["matched_skills"] + result["missing_skills"]:
        assert f"<li>{skill}</li>" in page


def test_api_documentation_stays_available():
    assert client.get("/docs").status_code == 200
    assert "/api/analyze" in client.get("/openapi.json").json()["paths"]

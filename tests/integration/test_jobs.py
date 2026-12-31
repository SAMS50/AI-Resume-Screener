import uuid

import pytest
from fastapi.testclient import TestClient

from rolefit.models import Role

JOB = {"title": "Backend Developer", "description": "Python and Docker."}


@pytest.fixture
def admin(account_app, sign_in):
    return sign_in(account_app, "admin@example.com", Role.ADMIN)


@pytest.fixture
def other_admin(account_app, sign_in):
    return sign_in(account_app, "other@example.com", Role.ADMIN)


@pytest.fixture
def user(account_app, sign_in):
    return sign_in(account_app, "user@example.com")


def create(person, **changes) -> dict:
    response = person.client.post(
        "/api/admin/jobs", json=JOB | changes, headers=person.csrf
    )
    assert response.status_code == 201
    return response.json()


def publish(person, job: dict, is_published: bool = True) -> None:
    response = person.client.patch(
        f"/api/admin/jobs/{job['id']}",
        json={"is_published": is_published},
        headers=person.csrf,
    )
    assert response.status_code == 200


def test_admin_manages_a_job_from_draft_to_deletion(admin):
    job = create(admin, title="  Backend Developer ")
    path = f"/api/admin/jobs/{job['id']}"
    assert (job["title"], job["is_published"]) == ("Backend Developer", False)

    edited = admin.client.patch(path, json={"title": "Engineer"}, headers=admin.csrf)

    assert edited.json()["title"] == "Engineer"
    assert edited.json()["description"] == JOB["description"]
    assert [item["id"] for item in admin.client.get("/api/admin/jobs").json()] == [
        job["id"]
    ]
    assert admin.client.delete(path, headers=admin.csrf).status_code == 204
    assert admin.client.get(path).status_code == 404


def test_users_see_only_published_jobs(admin, user):
    draft, job = create(admin, title="Draft"), create(admin)
    publish(admin, job)

    listed = user.client.get("/api/jobs").json()

    assert listed == [{"id": job["id"], **JOB}]
    assert user.client.get(f"/api/jobs/{job['id']}").json() == listed[0]
    assert user.client.get(f"/api/jobs/{draft['id']}").status_code == 404

    publish(admin, job, is_published=False)
    assert user.client.get(f"/api/jobs/{job['id']}").status_code == 404


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/admin/jobs"),
        ("POST", "/api/admin/jobs"),
        ("GET", "/api/admin/jobs/{id}"),
        ("PATCH", "/api/admin/jobs/{id}"),
        ("DELETE", "/api/admin/jobs/{id}"),
    ],
)
def test_job_administration_is_closed_to_users_and_visitors(
    account_app, admin, user, method, path
):
    job = create(admin)
    publish(admin, job)
    url = path.format(id=job["id"])
    body = {"json": JOB} if method in ("POST", "PATCH") else {}

    visitor = TestClient(account_app).request(method, url, **body)
    as_user = user.client.request(method, url, headers=user.csrf, **body)

    assert visitor.status_code == 401
    assert as_user.status_code == 403
    assert (
        admin.client.get(f"/api/admin/jobs/{job['id']}").json()["title"]
        == (JOB["title"])
    )


@pytest.mark.parametrize("path", ["/api/jobs", f"/api/jobs/{uuid.uuid4()}"])
def test_visitors_cannot_browse_jobs(account_app, path):
    assert TestClient(account_app).get(path).status_code == 401


def test_admins_cannot_reach_jobs_of_other_admins(admin, other_admin):
    job = create(admin)
    publish(admin, job)
    path = f"/api/admin/jobs/{job['id']}"

    responses = [
        other_admin.client.get(path),
        other_admin.client.patch(
            path, json={"title": "Taken over"}, headers=other_admin.csrf
        ),
        other_admin.client.delete(path, headers=other_admin.csrf),
    ]

    assert [response.status_code for response in responses] == [404, 404, 404]
    assert other_admin.client.get("/api/admin/jobs").json() == []
    assert admin.client.get(path).json()["title"] == JOB["title"]


@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
def test_changes_need_a_csrf_token(admin, method):
    job = create(admin)
    url = "/api/admin/jobs" + ("" if method == "POST" else f"/{job['id']}")
    body = {} if method == "DELETE" else {"json": JOB}

    assert admin.client.request(method, url, **body).status_code == 403


@pytest.mark.parametrize(
    "change",
    [
        {"title": " "},
        {"title": "a" * 121},
        {"title": None},
        {"description": "123"},
        {"description": "a" * 50_001},
        {"owner_id": str(uuid.uuid4())},
    ],
    ids=["blank", "long", "null", "unreadable", "too-long", "owner"],
)
def test_invalid_job_fields_are_rejected(admin, change):
    job = create(admin)

    created = admin.client.post(
        "/api/admin/jobs", json=JOB | change, headers=admin.csrf
    )
    updated = admin.client.patch(
        f"/api/admin/jobs/{job['id']}", json=change, headers=admin.csrf
    )

    assert created.status_code == updated.status_code == 422
    assert len(admin.client.get("/api/admin/jobs").json()) == 1


def test_lists_are_paged(admin):
    for number in range(3):
        create(admin, title=f"Job {number}")

    pages = [
        admin.client.get(f"/api/admin/jobs?limit=2&offset={offset}").json()
        for offset in (0, 2)
    ]

    assert [len(page) for page in pages] == [2, 1]
    assert len({job["id"] for page in pages for job in page}) == 3
    assert admin.client.get("/api/admin/jobs?limit=101").status_code == 422

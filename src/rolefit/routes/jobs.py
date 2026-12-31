import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from rolefit.dao.jobs import JobDAO
from rolefit.dependencies.auth import CurrentAdmin, get_current_user
from rolefit.dependencies.database import DatabaseSession
from rolefit.schemas.errors import error_responses
from rolefit.schemas.jobs import JobCreate, JobResponse, JobUpdate, OwnedJobResponse
from rolefit.services.jobs import JobManager, get_published_job

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]

router = APIRouter(
    prefix="/api/jobs",
    tags=["Jobs"],
    dependencies=[Depends(get_current_user)],
    responses=error_responses(401, 422, 429, 503),
)
admin_router = APIRouter(
    prefix="/api/admin/jobs",
    tags=["Job administration"],
    responses=error_responses(401, 403, 422, 429, 503),
)


@router.get("", summary="List published jobs")
def list_jobs(
    session: DatabaseSession, limit: Limit = 20, offset: Offset = 0
) -> list[JobResponse]:
    jobs = JobDAO(session).list_published(limit, offset)
    return [JobResponse.model_validate(job) for job in jobs]


@router.get("/{job_id}", summary="Show a published job", responses=error_responses(404))
def show_job(job_id: uuid.UUID, session: DatabaseSession) -> JobResponse:
    return JobResponse.model_validate(get_published_job(session, job_id))


def get_job_manager(session: DatabaseSession, admin: CurrentAdmin) -> JobManager:
    return JobManager(session, admin)


CurrentJobManager = Annotated[JobManager, Depends(get_job_manager)]


@admin_router.get("", summary="List your jobs")
def list_own_jobs(
    jobs: CurrentJobManager, limit: Limit = 20, offset: Offset = 0
) -> list[OwnedJobResponse]:
    return [OwnedJobResponse.model_validate(job) for job in jobs.list(limit, offset)]


@admin_router.post(
    "",
    status_code=201,
    summary="Create an unpublished job",
    responses=error_responses(413),
)
def create_job(job: JobCreate, jobs: CurrentJobManager) -> OwnedJobResponse:
    return OwnedJobResponse.model_validate(jobs.create(job.title, job.description))


@admin_router.get(
    "/{job_id}", summary="Show one of your jobs", responses=error_responses(404)
)
def show_own_job(job_id: uuid.UUID, jobs: CurrentJobManager) -> OwnedJobResponse:
    return OwnedJobResponse.model_validate(jobs.get(job_id))


@admin_router.patch(
    "/{job_id}",
    summary="Edit, publish or unpublish one of your jobs",
    responses=error_responses(404, 413),
)
def update_job(
    job_id: uuid.UUID, changes: JobUpdate, jobs: CurrentJobManager
) -> OwnedJobResponse:
    job = jobs.update(job_id, changes.model_dump(exclude_unset=True))
    return OwnedJobResponse.model_validate(job)


@admin_router.delete(
    "/{job_id}",
    status_code=204,
    summary="Delete one of your jobs",
    responses=error_responses(404),
)
def delete_job(job_id: uuid.UUID, jobs: CurrentJobManager) -> None:
    jobs.delete(job_id)

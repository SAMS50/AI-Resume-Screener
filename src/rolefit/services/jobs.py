import uuid
from collections.abc import Sequence

from sqlalchemy.orm import Session

from rolefit.core.exceptions import NotFoundError
from rolefit.dao.jobs import JobDAO
from rolefit.models import JobDescription, User
from rolefit.services.resume_input import validate_text


class JobManager:
    """Manages the jobs of one admin. Jobs of others behave as if they did not exist."""

    def __init__(self, session: Session, owner: User) -> None:
        self._session = session
        self._jobs = JobDAO(session)
        self._owner_id = owner.id

    def list(self, limit: int, offset: int) -> Sequence[JobDescription]:
        return self._jobs.list_owned(self._owner_id, limit, offset)

    def get(self, job_id: uuid.UUID) -> JobDescription:
        return found(self._jobs.get_owned(job_id, self._owner_id))

    def create(self, title: str, description: str) -> JobDescription:
        validate_text("job description", description)
        job = JobDescription(
            owner_id=self._owner_id, title=title, description=description
        )
        self._jobs.add(job)
        self._session.commit()
        return job

    def update(self, job_id: uuid.UUID, changes: dict) -> JobDescription:
        job = self.get(job_id)
        if "description" in changes:
            validate_text("job description", changes["description"])
        for name, value in changes.items():
            setattr(job, name, value)
        self._session.commit()
        return job

    def delete(self, job_id: uuid.UUID) -> None:
        self._jobs.delete(self.get(job_id))
        self._session.commit()


def get_published_job(session: Session, job_id: uuid.UUID) -> JobDescription:
    return found(JobDAO(session).get_published(job_id))


def found(job: JobDescription | None) -> JobDescription:
    if job is None:
        raise NotFoundError("This job does not exist or is not available.")
    return job

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from rolefit.models import JobDescription

NEWEST_FIRST = (JobDescription.created_at.desc(), JobDescription.id)


class JobDAO:
    """Every read is limited to published jobs or to the jobs of one owner."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_published(self, limit: int, offset: int) -> Sequence[JobDescription]:
        query = select(JobDescription).where(JobDescription.is_published)
        return self._session.scalars(
            query.order_by(*NEWEST_FIRST).limit(limit).offset(offset)
        ).all()

    def get_published(self, job_id: uuid.UUID) -> JobDescription | None:
        return self._session.scalar(
            select(JobDescription).where(
                JobDescription.id == job_id, JobDescription.is_published
            )
        )

    def list_owned(
        self, owner_id: uuid.UUID, limit: int, offset: int
    ) -> Sequence[JobDescription]:
        query = select(JobDescription).where(JobDescription.owner_id == owner_id)
        return self._session.scalars(
            query.order_by(*NEWEST_FIRST).limit(limit).offset(offset)
        ).all()

    def get_owned(
        self, job_id: uuid.UUID, owner_id: uuid.UUID
    ) -> JobDescription | None:
        return self._session.scalar(
            select(JobDescription).where(
                JobDescription.id == job_id, JobDescription.owner_id == owner_id
            )
        )

    def add(self, job: JobDescription) -> None:
        self._session.add(job)

    def delete(self, job: JobDescription) -> None:
        self._session.delete(job)

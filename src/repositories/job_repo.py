"""Processing-job repository."""

from __future__ import annotations

from src.models.job import ProcessingJob
from src.repositories.base import BaseRepository


class JobRepository(BaseRepository[ProcessingJob]):
    model = ProcessingJob

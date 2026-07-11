"""Request/response DTOs for the FastAPI layer."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class RepositoryCreateLocal(BaseModel):
    path: str
    display_name: str | None = None


class RepositoryCreateUrl(BaseModel):
    url: str
    display_name: str | None = None
    branch: str | None = None


class RepositoryOut(BaseModel):
    id: str
    source_type: str
    source_uri: str
    display_name: str
    default_branch: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SnapshotOut(BaseModel):
    id: str
    repository_id: str
    commit_sha: str | None
    status: str
    file_count: int
    language_summary: dict
    indexed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class IssueCreate(BaseModel):
    snapshot_id: str
    title: str
    description: str


class IssueOut(BaseModel):
    id: str
    snapshot_id: str
    title: str
    description: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RunCreate(BaseModel):
    pass


class RunOut(BaseModel):
    id: str
    issue_id: str
    status: str
    current_state: str
    provider: str
    model_name: str
    iteration_count: int
    started_at: datetime
    finished_at: datetime | None
    result_json: dict | None

    model_config = {"from_attributes": True}


class RunEventOut(BaseModel):
    sequence_number: int
    event_type: str
    state: str
    payload: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class EvidenceOut(BaseModel):
    path: str
    start_line: int
    end_line: int
    score: float
    retrieval_method: str
    reason: str

    model_config = {"from_attributes": True}

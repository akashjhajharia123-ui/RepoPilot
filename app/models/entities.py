from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_type: Mapped[str] = mapped_column(String(20))  # local | git_url
    source_uri: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(255))
    default_branch: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    snapshots: Mapped[list[RepositorySnapshot]] = relationship(back_populates="repository")


class RepositorySnapshot(Base):
    __tablename__ = "repository_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id"))
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    snapshot_path: Mapped[str] = mapped_column(Text)
    indexed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="created")
    file_count: Mapped[int] = mapped_column(Integer, default=0)
    language_summary: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    repository: Mapped[Repository] = relationship(back_populates="snapshots")
    documents: Mapped[list[CodeDocument]] = relationship(back_populates="snapshot")
    issues: Mapped[list[Issue]] = relationship(back_populates="snapshot")


class CodeDocument(Base):
    __tablename__ = "code_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id"))
    path: Mapped[str] = mapped_column(String(1024))
    language: Mapped[str] = mapped_column(String(50))
    content_hash: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    is_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    doc_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    snapshot: Mapped[RepositorySnapshot] = relationship(back_populates="documents")
    chunks: Mapped[list[CodeChunk]] = relationship(back_populates="document")


class CodeChunk(Base):
    __tablename__ = "code_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(ForeignKey("code_documents.id"))
    chunk_index: Mapped[int] = mapped_column(Integer)
    symbol_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    symbol_kind: Mapped[str | None] = mapped_column(String(50), nullable=True)
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    lexical_tokens: Mapped[list] = mapped_column(JSON, default=list)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)

    document: Mapped[CodeDocument] = relationship(back_populates="chunks")


class Issue(Base):
    __tablename__ = "issues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("repository_snapshots.id"))
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_at: Mapped[datetime] = mapped_column(default=_now)

    snapshot: Mapped[RepositorySnapshot] = relationship(back_populates="issues")
    runs: Mapped[list[AgentRun]] = relationship(back_populates="issue")


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    issue_id: Mapped[str] = mapped_column(ForeignKey("issues.id"))
    status: Mapped[str] = mapped_column(String(30), default="RECEIVED")
    current_state: Mapped[str] = mapped_column(String(30), default="RECEIVED")
    provider: Mapped[str] = mapped_column(String(50), default="fake")
    model_name: Mapped[str] = mapped_column(String(100), default="fake-deterministic-v1")
    prompt_version: Mapped[str] = mapped_column(String(20), default="v1")
    started_at: Mapped[datetime] = mapped_column(default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)
    iteration_count: Mapped[int] = mapped_column(Integer, default=0)
    result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    issue: Mapped[Issue] = relationship(back_populates="runs")
    events: Mapped[list[RunEvent]] = relationship(back_populates="run")
    evidence: Mapped[list[RetrievalEvidence]] = relationship(back_populates="run")
    patches: Mapped[list[PatchCandidate]] = relationship(back_populates="run")


class RetrievalEvidence(Base):
    __tablename__ = "retrieval_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"))
    path: Mapped[str] = mapped_column(String(1024))
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    score: Mapped[float] = mapped_column()
    retrieval_method: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(Text)

    run: Mapped[AgentRun] = relationship(back_populates="evidence")


class PatchCandidate(Base):
    __tablename__ = "patch_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"))
    iteration: Mapped[int] = mapped_column(Integer)
    diff: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    risk_level: Mapped[str] = mapped_column(String(10), default="MEDIUM")
    created_at: Mapped[datetime] = mapped_column(default=_now)

    run: Mapped[AgentRun] = relationship(back_populates="patches")
    validations: Mapped[list[ValidationRun]] = relationship(back_populates="patch_candidate")


class ValidationRun(Base):
    __tablename__ = "validation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patch_candidate_id: Mapped[str] = mapped_column(ForeignKey("patch_candidates.id"))
    command: Mapped[str] = mapped_column(String(500))
    exit_code: Mapped[int | None] = mapped_column(nullable=True)
    timed_out: Mapped[bool] = mapped_column(Boolean, default=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    stdout_excerpt: Mapped[str] = mapped_column(Text, default="")
    stderr_excerpt: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="unknown")

    patch_candidate: Mapped[PatchCandidate] = relationship(back_populates="validations")


class RunEvent(Base):
    __tablename__ = "run_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"))
    sequence_number: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(50))
    state: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    run: Mapped[AgentRun] = relationship(back_populates="events")

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models import Repository, RepositorySnapshot
from app.schemas.api import (
    RepositoryCreateLocal,
    RepositoryCreateUrl,
    RepositoryOut,
    SnapshotOut,
)
from app.services.indexing_service import index_snapshot
from app.services.ingestion_service import IngestionError, ingest_git_url, ingest_local_repository

router = APIRouter(prefix="/api/v1", tags=["repositories"])


@router.post("/repositories", response_model=RepositoryOut, status_code=201)
def create_repository_local(payload: RepositoryCreateLocal, db: Session = Depends(get_db)):
    try:
        repository, _snapshot = ingest_local_repository(
            db, path=payload.path, display_name=payload.display_name
        )
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return repository


@router.post("/repositories/from-url", response_model=RepositoryOut, status_code=201)
def create_repository_url(payload: RepositoryCreateUrl, db: Session = Depends(get_db)):
    try:
        repository, _snapshot = ingest_git_url(
            db, url=payload.url, display_name=payload.display_name, branch=payload.branch
        )
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return repository


@router.get("/repositories", response_model=list[RepositoryOut])
def list_repositories(db: Session = Depends(get_db)):
    return db.query(Repository).order_by(Repository.created_at.desc()).all()


@router.get("/repositories/{repository_id}", response_model=RepositoryOut)
def get_repository(repository_id: str, db: Session = Depends(get_db)):
    repo = db.get(Repository, repository_id)
    if not repo:
        raise HTTPException(status_code=404, detail="repository not found")
    return repo


@router.get("/repositories/{repository_id}/snapshots", response_model=list[SnapshotOut])
def list_snapshots(repository_id: str, db: Session = Depends(get_db)):
    return (
        db.query(RepositorySnapshot)
        .filter(RepositorySnapshot.repository_id == repository_id)
        .order_by(RepositorySnapshot.created_at.desc())
        .all()
    )


@router.get("/snapshots/{snapshot_id}", response_model=SnapshotOut)
def get_snapshot(snapshot_id: str, db: Session = Depends(get_db)):
    snap = db.get(RepositorySnapshot, snapshot_id)
    if not snap:
        raise HTTPException(status_code=404, detail="snapshot not found")
    return snap


@router.post("/snapshots/{snapshot_id}/index", response_model=SnapshotOut)
def index_snapshot_endpoint(snapshot_id: str, db: Session = Depends(get_db)):
    snap = db.get(RepositorySnapshot, snapshot_id)
    if not snap:
        raise HTTPException(status_code=404, detail="snapshot not found")
    return index_snapshot(db, snap)


@router.get("/snapshots/{snapshot_id}/index/status", response_model=SnapshotOut)
def index_status(snapshot_id: str, db: Session = Depends(get_db)):
    snap = db.get(RepositorySnapshot, snapshot_id)
    if not snap:
        raise HTTPException(status_code=404, detail="snapshot not found")
    return snap

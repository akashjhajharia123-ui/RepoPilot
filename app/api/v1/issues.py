from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models import Issue, RepositorySnapshot
from app.schemas.api import IssueCreate, IssueOut

router = APIRouter(prefix="/api/v1", tags=["issues"])


@router.post("/issues", response_model=IssueOut, status_code=201)
def create_issue(payload: IssueCreate, db: Session = Depends(get_db)):
    snapshot = db.get(RepositorySnapshot, payload.snapshot_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="snapshot not found")
    issue = Issue(snapshot_id=snapshot.id, title=payload.title, description=payload.description)
    db.add(issue)
    db.commit()
    return issue


@router.get("/issues/{issue_id}", response_model=IssueOut)
def get_issue(issue_id: str, db: Session = Depends(get_db)):
    issue = db.get(Issue, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="issue not found")
    return issue

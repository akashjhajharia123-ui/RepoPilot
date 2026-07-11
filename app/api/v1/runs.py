from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models import AgentRun, Issue, RetrievalEvidence, RunEvent
from app.schemas.api import EvidenceOut, RunEventOut, RunOut
from app.services.agent_run_service import AgentRunOrchestrator

router = APIRouter(prefix="/api/v1", tags=["runs"])


@router.post("/issues/{issue_id}/runs", response_model=RunOut, status_code=201)
def create_run(issue_id: str, db: Session = Depends(get_db)):
    issue = db.get(Issue, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="issue not found")
    orchestrator = AgentRunOrchestrator(db)
    run = orchestrator.run(issue)
    return run


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, db: Session = Depends(get_db)):
    run = db.get(AgentRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="run not found")
    return run


@router.get("/runs/{run_id}/events", response_model=list[RunEventOut])
def get_run_events(run_id: str, db: Session = Depends(get_db)):
    return (
        db.query(RunEvent)
        .filter(RunEvent.run_id == run_id)
        .order_by(RunEvent.sequence_number)
        .all()
    )


@router.get("/runs/{run_id}/diff")
def get_run_diff(run_id: str, db: Session = Depends(get_db)):
    run = db.get(AgentRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="run not found")
    diff = (run.result_json or {}).get("diff")
    return {"run_id": run_id, "diff": diff}


@router.get("/runs/{run_id}/evidence", response_model=list[EvidenceOut])
def get_run_evidence(run_id: str, db: Session = Depends(get_db)):
    return db.query(RetrievalEvidence).filter(RetrievalEvidence.run_id == run_id).all()

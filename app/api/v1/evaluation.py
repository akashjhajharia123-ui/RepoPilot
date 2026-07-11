"""Serves the most recently generated evaluation report to the frontend
dashboard. Never fabricates a report: if none has been generated yet
(scripts/run_evals.py has not been run), returns 404 with a clear message."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/v1", tags=["evaluation"])

REPORT_PATH = Path(__file__).resolve().parents[3] / "evals" / "reports" / "eval_report.json"


@router.get("/evals/report")
def get_eval_report():
    if not REPORT_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="No evaluation report found yet. Run `python scripts/run_evals.py` first.",
        )
    return json.loads(REPORT_PATH.read_text())

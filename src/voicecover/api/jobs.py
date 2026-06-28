"""api/jobs.py — ジョブ進捗のエンドポイント。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..jobs import get_job

router = APIRouter(tags=["jobs"])


@router.get("/api/jobs/{jid}")
def job_status(jid: str):
    j = get_job(jid)
    if not j:
        raise HTTPException(404, "job not found")
    return j

"""api/speakers.py — 話者（声データ）のエンドポイント。"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, UploadFile

from ..services import speakers as svc
from ..audio.analyze import analyze
from ..jobs import run_job
from .deps import save_upload

router = APIRouter(tags=["speakers"])


@router.get("/api/speakers")
def list_speakers():
    return svc.list_speakers()


@router.post("/api/speakers")
def add_speaker(name: str = Form(...)):
    return svc.create_speaker(name)


@router.delete("/api/speakers/{name}")
def del_speaker(name: str):
    return svc.delete_speaker(name)


@router.get("/api/speakers/{name}/files")
def speaker_files(name: str):
    return svc.list_speaker_files(name)


@router.delete("/api/speakers/{name}/files/{filename}")
def del_voice(name: str, filename: str):
    return svc.delete_voice(name, filename)


@router.post("/api/analyze")
async def analyze_ep(file: UploadFile = File(...)):
    p = save_upload(file)
    try:
        return analyze(p)
    finally:
        p.unlink(missing_ok=True)


def _import_and_cleanup(speaker, path, mode, orig_name, progress=None):
    try:
        return svc.import_voice(speaker, path, mode=mode,
                                name=Path(orig_name).stem, progress=progress)
    finally:
        Path(path).unlink(missing_ok=True)


@router.post("/api/speakers/{name}/voices")
async def add_voice(name: str, file: UploadFile = File(...), mode: str = Form("auto")):
    p = save_upload(file)
    jid = run_job(_import_and_cleanup, name, p, mode, file.filename)
    return {"job": jid}


@router.post("/api/speakers/{name}/zip")
def speaker_zip(name: str):
    return svc.make_dataset_zip(name)

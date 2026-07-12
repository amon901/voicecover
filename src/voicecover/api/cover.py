"""api/cover.py — カバー作成のエンドポイント。"""
from __future__ import annotations

import shutil

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from .. import config
from ..paths import resolve_under
from ..services import cover as svc
from ..jobs import run_job, enqueue

router = APIRouter(tags=["cover"])


# YouTube等からの取り込み。通常UIからは外し、隠しページ(#/youtube)からのみ使う（個人利用専用）。
@router.post("/api/cover/download")
def cover_dl(url: str = Form(...), name: str = Form(None)):
    return {"job": run_job(svc.download, url, name)}


# 通常のカバー元はユーザーが音源をアップロードして用意する（権利を持つ音源を想定）。
@router.post("/api/cover/upload-source")
async def upload_source(file: UploadFile = File(...)):
    try:
        return svc.save_source(file.filename, file.file)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/api/cover/separate")
def cover_sep(file: str = Form(...), karaoke_model: str = Form("best")):
    # karaoke_model: none / fast / balanced / best(=roformer, 既定)
    # DB キューに積んで即返す。分離(Demucs/CPU)はワーカーが実行する。
    return {"job": enqueue("separate", {"file": file, "karaoke_model": karaoke_model})}


@router.post("/api/cover/upload-converted")
async def upload_converted(song: str = Form(...), file: UploadFile = File(...)):
    dst_dir = resolve_under(config.COVER_WORK, song)   # cover_work 配下・安全な名前に限定
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / "converted_vocal.wav"
    with open(dst, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"saved": str(dst)}


@router.post("/api/cover/mix")
def cover_mix(song: str = Form(...), vocal: str = Form("converted_vocal.wav"),
              vocal_gain: float = Form(0.0), inst_gain: float = Form(0.0)):
    try:
        return svc.mix(song, vocal, vocal_gain, inst_gain)
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(400, str(e))


@router.get("/api/cover/sources")
def cover_sources():
    return svc.list_cover_sources()


@router.get("/api/cover/works")
def cover_works():
    return svc.list_cover_works()


@router.get("/api/cover/outputs")
def cover_outputs():
    return svc.list_cover_outputs()


@router.delete("/api/cover/works/{song}")
def del_work(song: str):
    return svc.delete_cover_work(song)


@router.delete("/api/cover/works/{song}/converted")
def del_converted(song: str):
    return svc.delete_converted(song)


@router.delete("/api/cover/outputs/{name}")
def del_output(name: str):
    return svc.delete_cover_output(name)


@router.post("/api/cover/works/{song}/settings")
def save_settings(song: str, speaker: str = Form(""), pitch: int = Form(0),
                  index_rate: float = Form(0.7), protect: float = Form(0.4),
                  volume_envelope: float = Form(0.25)):
    return svc.save_convert_settings(song, speaker=speaker, pitch=pitch, index_rate=index_rate,
                                     protect=protect, volume_envelope=volume_envelope)

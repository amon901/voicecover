"""api/misc.py — 手順テキストと音声配信。"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from .. import config

router = APIRouter(tags=["misc"])


@router.get("/api/guide", response_class=PlainTextResponse)
def guide():
    g = config.GUIDE_PATH
    return g.read_text(encoding="utf-8") if g.exists() else "# 手順ファイルが見つかりません"


@router.get("/api/audio")
def audio(path: str):
    """試聴用の音声配信。data ディレクトリ配下のみ許可（パストラバーサル対策）。"""
    p = Path(path)
    if not p.is_absolute():
        p = config.DATA_DIR / path
    p = p.resolve()
    if not str(p).startswith(str(config.DATA_DIR.resolve())) or not p.exists():
        raise HTTPException(404, "not found")
    # ファイルを差し替えたら必ず最新が再生されるよう、キャッシュさせない。
    return FileResponse(str(p), headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

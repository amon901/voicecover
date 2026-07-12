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
    """試聴用の音声配信。data ディレクトリ配下の音声ファイルのみ許可（パストラバーサル対策）。"""
    root = config.DATA_DIR.resolve()
    p = Path(path)
    if not p.is_absolute():
        p = root / path
    p = p.resolve()
    # data 配下であること・実在すること・音声拡張子であることを厳密に検証。
    # （startswith 前方一致だと data-evil/ 等をすり抜けるため is_relative_to で判定）
    if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower() not in config.AUDIO_EXTS:
        raise HTTPException(404, "not found")
    # ファイルを差し替えたら必ず最新が再生されるよう、キャッシュさせない。
    return FileResponse(str(p), headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

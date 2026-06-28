"""api/deps.py — ルータ共通のヘルパ。"""
from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import UploadFile

from .. import config


def save_upload(up: UploadFile) -> Path:
    """アップロードを uploads/ に一時保存してパスを返す。"""
    dst = config.UPLOADS / Path(up.filename).name
    with open(dst, "wb") as f:
        shutil.copyfileobj(up.file, f)
    return dst

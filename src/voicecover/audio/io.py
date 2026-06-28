"""audio/io.py — ffmpeg デコードと音声読み込みのヘルパ。"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from .. import config


def ensure_ffmpeg_on_path() -> None:
    """audio-separator はシステム ffmpeg を呼ぶので、同梱ffmpegをPATHに通す。"""
    if config.FFMPEG_DIR not in os.environ.get("PATH", ""):
        os.environ["PATH"] = config.FFMPEG_DIR + os.pathsep + os.environ.get("PATH", "")


def ffmpeg_decode(src: Path, dst: Path, *, stereo: bool, sr: int | None) -> None:
    """任意音声を wav にデコード。sr=None なら元のサンプルレートを保持。"""
    cmd = [config.FFMPEG, "-y", "-i", str(src), "-vn", "-ac", "2" if stereo else "1"]
    if sr:
        cmd += ["-ar", str(sr)]
    cmd += ["-c:a", "pcm_s16le", str(dst)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def read_any(src: Path) -> tuple[np.ndarray, int]:
    """wav/flac は直接、それ以外は ffmpeg で元srのままデコードして読む。(samples,ch)。"""
    src = Path(src)
    if src.suffix.lower() in (".wav", ".flac"):
        audio, sr = sf.read(str(src), dtype="float32", always_2d=True)
        return audio, sr
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "a.wav"
        ffmpeg_decode(src, tmp, stereo=True, sr=None)
        audio, sr = sf.read(str(tmp), dtype="float32", always_2d=True)
    return audio, sr


def find_ytdlp() -> str:
    exe = shutil.which("yt-dlp")
    if exe:
        return exe
    cand = Path.home() / "AppData/Local/Programs/Python/Python312/Scripts/yt-dlp.exe"
    return str(cand) if cand.exists() else "yt-dlp"

"""audio/analyze.py — 学習データとしてのクリーン度判定。"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .. import config
from .io import read_any


def analyze(src_path) -> dict:
    """音声を解析し、学習データとして「クリーンか / クリーン化が必要か」を判定。"""
    audio, sr = read_any(Path(src_path))
    dur = len(audio) / sr if sr else 0.0
    ch = audio.shape[1]
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    reasons = []
    if ch > 1:
        reasons.append("ステレオ（モノにすべき）")
    if sr != config.SR:
        reasons.append(f"{sr}Hz（44.1kHzにすべき）")
    if peak >= 0.999:
        reasons.append("クリップ＝音割れ/伴奏混入の疑い")
    is_clean = ch == 1 and sr == config.SR and peak < 0.999
    return {
        "duration": round(dur, 1), "samplerate": sr, "channels": ch,
        "peak": round(peak, 3), "is_clean": is_clean,
        "needs_cleaning": not is_clean, "reasons": reasons,
    }

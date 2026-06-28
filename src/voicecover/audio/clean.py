"""audio/clean.py — 学習データ向けの整形（mono / 44.1k / 正規化）。"""
from __future__ import annotations

import numpy as np
import torch

from .. import config


def to_clean_mono(audio2d: np.ndarray, sr: int) -> np.ndarray:
    """mono / 44.1kHz / -1.5dBFS 正規化 の float32 に整える。"""
    mono = audio2d.mean(axis=1) if audio2d.ndim == 2 else audio2d
    if sr != config.SR:
        import torchaudio.functional as AF
        mono = AF.resample(torch.from_numpy(mono[None, :].copy()), sr, config.SR)[0].numpy()
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    if peak > 0:
        mono = mono * (config.TARGET_PEAK / peak)
    return mono.astype(np.float32)

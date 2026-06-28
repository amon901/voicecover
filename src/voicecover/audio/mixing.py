"""audio/mixing.py — ミックス用の小ヘルパ（純粋な配列操作）。"""
from __future__ import annotations

import numpy as np


def as_stereo(x: np.ndarray) -> np.ndarray:
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return x[:, :2]

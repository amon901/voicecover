"""paths.py — ユーザー入力をパスに使う際の安全化ヘルパ。

話者名・曲名・ファイル名などのユーザー入力をそのままパスに連結すると、'..' や
区切り文字でディレクトリ外へ出られてしまう（任意ファイルの読取・書込・削除）。
safe_segment で 1 セグメントに正規化し、resolve_under で基底ディレクトリ配下に
封じ込める（二重防御）。
"""
from __future__ import annotations

from pathlib import Path


def safe_segment(name: str) -> str:
    """パスの 1 セグメントとして安全な名前へ正規化する。

    英数字（Unicode 可＝日本語の話者名も許可）と `_ - .` のみ許可し、区切り文字・
    親参照（..）・NUL・空文字を拒否する。危険な入力は ValueError を投げる。
    create_speaker の既存サニタイズと整合。
    """
    s = str(name)
    if "/" in s or "\\" in s or "\x00" in s:
        raise ValueError(f"不正な名前です: {name!r}")
    cleaned = "".join(c for c in s if c.isalnum() or c in "_-.")
    cleaned = cleaned.strip("._-")
    if not cleaned or ".." in cleaned:
        raise ValueError(f"不正な名前です: {name!r}")
    return cleaned


def resolve_under(base_dir: Path, *segments: str) -> Path:
    """base_dir 配下の安全なパスを返す。

    各セグメントを safe_segment で正規化し、resolve() 後に base_dir 配下である
    ことを検証する。範囲外なら ValueError。
    """
    base_r = base_dir.resolve()
    p = base_r
    for seg in segments:
        p = p / safe_segment(seg)
    p = p.resolve()
    if p != base_r and base_r not in p.parents:
        raise ValueError("パスが許可範囲外です")
    return p

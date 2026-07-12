"""services/speakers.py — 話者（声データ）の管理と取り込み。"""
from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path

import soundfile as sf

from .. import config
from ..audio import clean, io, separation
from ..audio.analyze import analyze
from ..paths import resolve_under, safe_segment


def list_speakers() -> list[dict]:
    out = []
    for d in sorted(p for p in config.DATASET.iterdir() if p.is_dir()):
        wavs = sorted(d.glob("*.wav"))
        total = 0.0
        for w in wavs:
            try:
                total += sf.info(str(w)).duration
            except Exception:
                pass
        out.append({"name": d.name, "files": len(wavs), "minutes": round(total / 60, 1)})
    return out


def create_speaker(name: str) -> dict:
    safe = safe_segment(name)
    (config.DATASET / safe).mkdir(parents=True, exist_ok=True)
    return {"name": safe}


def delete_speaker(name: str) -> dict:
    d = resolve_under(config.DATASET, name)   # DATASET 配下に限定（'..' 等を拒否）
    if d.is_dir():
        shutil.rmtree(d)
    return {"deleted": safe_segment(name)}


def list_speaker_files(speaker: str) -> list[dict]:
    d = resolve_under(config.DATASET, speaker)
    if not d.is_dir():
        return []
    rows = []
    for w in sorted(d.glob("*.wav")):
        a = analyze(w)
        a["name"] = w.name
        rows.append(a)
    return rows


def delete_voice(speaker: str, filename: str) -> dict:
    f = resolve_under(config.DATASET, speaker, filename)   # DATASET/<speaker> 配下に限定
    if f.is_file():
        f.unlink()
    return {"deleted": safe_segment(filename)}


def import_voice(speaker: str, src_path, mode: str = "auto", name: str | None = None,
                 progress=None) -> dict:
    """声を dataset/<speaker>/ に追加。mode: auto(自動判定) / clean(強制分離) / raw(整形のみ)。"""
    sp_dir = resolve_under(config.DATASET, speaker)   # DATASET 配下に限定
    sp_dir.mkdir(parents=True, exist_ok=True)
    src = Path(src_path)   # 呼び出し側で保存した一時ファイル（信頼できる内部パス）
    try:
        stem = safe_segment(name or src.stem)   # 出力ファイル名を安全化
    except ValueError:
        stem = "voice"
    out = sp_dir / f"{stem}.wav"

    info = analyze(src)
    do_clean = mode == "clean" or (mode == "auto" and info["needs_cleaning"])

    with tempfile.TemporaryDirectory() as td:
        if do_clean:
            tmp = Path(td) / "in.wav"
            io.ffmpeg_decode(src, tmp, stereo=True, sr=config.SR)
            # まず高精度の roformer。失敗時は Demucs にフォールバック。
            try:
                voc_path = separation.separate_vocals_roformer(tmp, td, progress=progress)
                if not voc_path or not Path(voc_path).exists():
                    raise RuntimeError("roformer出力なし")
                vocals, sr = sf.read(str(voc_path), dtype="float32", always_2d=True)
                method = "roformer+clean"
            except Exception:
                vocals, sr = separation.separate_vocals_demucs(tmp, progress=progress)
                method = "demucs+clean"
            mono = clean.to_clean_mono(vocals, sr)
        else:
            audio, sr = io.read_any(src)
            mono = clean.to_clean_mono(audio, sr)
            method = "format-only"

    sf.write(str(out), mono, config.SR, subtype="PCM_16")
    return {"file": out.name, "speaker": safe_segment(speaker), "method": method,
            "duration": round(len(mono) / config.SR, 1), "analysis": info}


def make_dataset_zip(speaker: str) -> dict:
    safe = safe_segment(speaker)
    d = config.DATASET / safe
    wavs = sorted(d.glob("*.wav"))
    if not wavs:
        raise ValueError(f"話者 {safe} に音声がありません")
    zip_path = config.DATA_DIR / f"{safe}_dataset.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for w in wavs:
            z.write(w, arcname=w.name)
    return {"zip": str(zip_path), "files": len(wavs),
            "size_mb": round(zip_path.stat().st_size / 1e6, 1)}

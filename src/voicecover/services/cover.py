"""services/cover.py — カバー作成（取り込み / 分離 / 変換設定 / ミックス / 一覧）。"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import soundfile as sf
import torch

from .. import config
from ..audio import io, separation
from ..audio.mixing import as_stereo
from ..paths import resolve_under, safe_segment


# ── 取り込み ───────────────────────────────────────────────
def save_source(filename: str, fileobj) -> dict:
    """アップロードされた音源を cover_src に保存（権利を持つ音源を想定）。"""
    ext = Path(filename or "").suffix.lower()
    if ext not in config.AUDIO_EXTS:
        raise ValueError(f"対応していない音声形式です（{ext or '不明'}）。mp3/wav/m4a/flac など。")
    dst = resolve_under(config.COVER_SRC, filename)   # cover_src 配下・安全な名前に限定
    with open(dst, "wb") as f:
        shutil.copyfileobj(fileobj, f)
    return {"name": dst.name}


def download(url: str, name: str | None = None, to_wav: bool = True, progress=None) -> dict:
    """YouTube等からの取り込み（個人利用専用・隠しUI経由）。"""
    u = urlparse(url or "")
    if u.scheme not in ("http", "https"):
        raise ValueError("http/https の URL のみ対応しています")
    if progress:
        progress("ダウンロード中…")
    ytdlp = io.find_ytdlp()
    out_name = safe_segment(name) if name else "%(title)s"   # 出力先を cover_src 内に固定
    out_tmpl = str(config.COVER_SRC / (out_name + ".%(ext)s"))
    cmd = [ytdlp, "--no-playlist", "--ffmpeg-location", config.FFMPEG_DIR, "-o", out_tmpl]
    cmd += ["-x", "--audio-format", "wav"] if to_wav else ["-f", "bestaudio"]
    cmd += ["--", url]   # url を位置引数として明示し、-... のオプション解釈を防ぐ
    before = set(config.COVER_SRC.iterdir())
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                   text=True, encoding="utf-8", errors="replace")
    new = [p for p in config.COVER_SRC.iterdir()
           if p not in before and p.suffix.lower() in config.AUDIO_EXTS]
    if not new:
        raise RuntimeError("ダウンロードに失敗しました")
    f = max(new, key=lambda p: p.stat().st_mtime)
    return {"file": f.name, "path": str(f)}


# ── 分離 ───────────────────────────────────────────────────
def separate_cover(src_path, karaoke_model=None, progress=None) -> dict:
    """曲を vocal/inst に分離 → cover_work/<song>/。
    karaoke_model 指定時は vocal をさらにリード/ハモリ分離し、vocal.wav をリードにする。"""
    src = resolve_under(config.COVER_SRC, src_path)   # cover_src 配下のファイルのみ（絶対パス/../を拒否）
    song = safe_segment(src.stem)
    out_dir = config.COVER_WORK / song
    out_dir.mkdir(parents=True, exist_ok=True)

    sr = separation.get_demucs().samplerate
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "in.wav"
        io.ffmpeg_decode(src, tmp, stereo=True, sr=sr)
        vocal_np, inst_np, sr = separation.split_vocal_inst(tmp, progress)

    sf.write(str(out_dir / "vocal.wav"), vocal_np, sr)
    sf.write(str(out_dir / "inst.wav"), inst_np, sr)
    duration = round(len(vocal_np) / sr, 1)

    # ハモリ分離（指定時）: vocal.wav(全ボーカル)からリードを取り出して vocal.wav にする。
    # 元の全ボーカルは full_vocal.wav、ハモリは harmony.wav として残す。
    mdl = config.KARAOKE_MODELS.get(karaoke_model or "none")
    if mdl:
        lead, harmony = separation.separate_karaoke(out_dir / "vocal.wav", out_dir, mdl, progress)
        if lead and lead.exists():
            (out_dir / "vocal.wav").replace(out_dir / "full_vocal.wav")
            lead.replace(out_dir / "vocal.wav")
            if harmony and harmony.exists():
                harmony.replace(out_dir / "harmony.wav")

    return {"song": song, "vocal": "vocal.wav", "inst": "inst.wav",
            "karaoke": karaoke_model or "none", "duration": duration}


# ── ミックス ───────────────────────────────────────────────
def mix(song: str, vocal_path, vocal_gain_db: float = 0.0, inst_gain_db: float = 0.0) -> dict:
    """変換後vocal + inst をミックス → cover_out/<song>_cover.wav。"""
    song = safe_segment(song)
    inst_p = resolve_under(config.COVER_WORK, song, "inst.wav")
    if not inst_p.exists():
        raise FileNotFoundError(f"伴奏が見つかりません: {inst_p}（先に分離してください）")
    # vocal は cover_work/<song>/ 配下のファイル名のみ許可（basename に限定）
    vp = resolve_under(config.COVER_WORK, song, Path(vocal_path).name)
    if not vp.exists():
        raise FileNotFoundError(f"変換後ボーカルが見つかりません: {vocal_path}")

    inst, sr = sf.read(str(inst_p), dtype="float32", always_2d=True)
    vocal, vsr = sf.read(str(vp), dtype="float32", always_2d=True)
    if vsr != sr:
        import torchaudio.functional as AF
        vocal = AF.resample(torch.from_numpy(vocal.T.copy()), vsr, sr).T.contiguous().numpy()
    inst, vocal = as_stereo(inst), as_stereo(vocal)
    n = min(len(inst), len(vocal))
    inst, vocal = inst[:n], vocal[:n]
    g = lambda db: float(10 ** (db / 20))
    out = inst * g(inst_gain_db) + vocal * g(vocal_gain_db)
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if peak > 0.99:
        out = out * (10 ** (-1.0 / 20) / peak)
    config.COVER_OUT.mkdir(parents=True, exist_ok=True)
    out_path = config.COVER_OUT / f"{song}_cover.wav"
    sf.write(str(out_path), out.astype(np.float32), sr, subtype="PCM_16")
    return {"file": out_path.name, "path": str(out_path), "duration": round(n / sr, 1)}


# ── 曲ごとの声変換パラメータ（cover_work/<song>/convert.json）────────
CONVERT_DEFAULTS = {
    "speaker": "",            # 使う声(モデル)名
    "pitch": 0,              # トランスポーズ（半音）。男→女曲は +12
    "index_rate": 0.7,       # どれくらいモデルの声に寄せるか（0〜1）
    "protect": 0.4,          # 子音/息の保護（0〜0.5）
    "volume_envelope": 0.25,  # 元ボーカルの音量変化への追従（0〜1）
}


def get_convert_settings(song: str) -> dict:
    s = dict(CONVERT_DEFAULTS)
    f = resolve_under(config.COVER_WORK, song, "convert.json")
    if f.exists():
        try:
            saved = json.loads(f.read_text(encoding="utf-8"))
            for k in CONVERT_DEFAULTS:
                if k in saved and saved[k] is not None:
                    s[k] = saved[k]
        except Exception:
            pass
    return s


def save_convert_settings(song: str, **kw) -> dict:
    s = get_convert_settings(song)
    for k, v in kw.items():
        if k in CONVERT_DEFAULTS and v is not None:
            s[k] = v
    d = resolve_under(config.COVER_WORK, song)
    d.mkdir(parents=True, exist_ok=True)
    (d / "convert.json").write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    return s


# ── 一覧・削除 ─────────────────────────────────────────────
def list_cover_sources() -> list[dict]:
    return [{"name": p.name} for p in sorted(config.COVER_SRC.iterdir())
            if p.suffix.lower() in config.AUDIO_EXTS]


def list_cover_works() -> list[dict]:
    out = []
    for d in sorted(p for p in config.COVER_WORK.iterdir() if p.is_dir()):
        c = d / "converted_vocal.wav"
        out.append({
            "song": d.name,
            "vocal": (d / "vocal.wav").exists(),
            "inst": (d / "inst.wav").exists(),
            "converted": c.exists(),
            "converted_mtime": int(c.stat().st_mtime) if c.exists() else 0,
            "settings": get_convert_settings(d.name),
        })
    return out


def list_cover_outputs() -> list[dict]:
    return [{"name": p.name, "mtime": int(p.stat().st_mtime)}
            for p in sorted(config.COVER_OUT.glob("*.wav"))]


def delete_cover_work(song: str) -> dict:
    d = resolve_under(config.COVER_WORK, song)
    if d.is_dir():
        shutil.rmtree(d)
    return {"deleted": safe_segment(song)}


def delete_converted(song: str) -> dict:
    f = resolve_under(config.COVER_WORK, song, "converted_vocal.wav")
    if f.is_file():
        f.unlink()
    return {"deleted": "converted_vocal.wav"}


def delete_cover_output(name: str) -> dict:
    f = resolve_under(config.COVER_OUT, name)
    if f.is_file():
        f.unlink()
    return {"deleted": safe_segment(name)}

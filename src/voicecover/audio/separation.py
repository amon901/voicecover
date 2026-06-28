"""audio/separation.py — Demucs / BS-Roformer によるボーカル・ハモリ分離（CPU）。"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from .. import config
from .io import ensure_ffmpeg_on_path

_demucs = None


def get_demucs():
    """Demucs(htdemucs) を遅延ロード（重いので初回のみ）。"""
    global _demucs
    if _demucs is None:
        from demucs.pretrained import get_model
        m = get_model("htdemucs")
        m.cpu().eval()
        _demucs = m
    return _demucs


def _new_separator(out_dir: Path):
    from audio_separator.separator import Separator
    config.SEPARATOR_CACHE.mkdir(parents=True, exist_ok=True)
    return Separator(output_dir=str(out_dir), output_format="WAV",
                     model_file_dir=str(config.SEPARATOR_CACHE))


def separate_vocals_roformer(input_wav, out_dir, progress=None):
    """roformer(BS-Roformer) で「声だけ」を高精度抽出。vocals の wav パスを返す。"""
    ensure_ffmpeg_on_path()
    out_dir = Path(out_dir)
    sep = _new_separator(out_dir)
    if progress:
        progress("高精度ボーカル抽出モデル(roformer)を読み込み中…")
    sep.load_model(model_filename=config.VOCAL_ROFORMER_MODEL)
    if progress:
        progress("声を抽出中…（roformerはCPUだと数分かかります）")
    outs = sep.separate(str(input_wav))
    for f in outs:
        if "(Vocals)" in f:
            return out_dir / Path(f).name
    return None


def separate_vocals_demucs(stereo_wav: Path, progress=None) -> tuple[np.ndarray, int]:
    """44.1k/stereo wav から Demucs でボーカルを抽出。(samples,ch) float32, sr。"""
    from demucs.apply import apply_model
    model = get_demucs()
    sources = list(model.sources)
    vidx = sources.index("vocals")
    sr = model.samplerate
    audio, _ = sf.read(str(stereo_wav), dtype="float32", always_2d=True)
    wav = torch.from_numpy(audio.T).contiguous()
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)
    ref = wav.mean(0)
    wav_n = (wav - ref.mean()) / (ref.std() + 1e-8)
    if progress:
        progress("Demucsでボーカルを分離中…")
    with torch.no_grad():
        out = apply_model(model, wav_n[None], device="cpu", shifts=0,
                          split=True, overlap=0.25, progress=False, num_workers=0)[0]
    out = out * ref.std() + ref.mean()
    return out[vidx].T.cpu().numpy().astype(np.float32), sr


def split_vocal_inst(stereo_wav: Path, progress=None) -> tuple[np.ndarray, np.ndarray, int]:
    """Demucsで vocal と inst(残り全stem合算) に分け、(vocal[n,ch], inst[n,ch], sr) を返す。"""
    from demucs.apply import apply_model
    model = get_demucs()
    sources = list(model.sources)
    vidx = sources.index("vocals")
    sr = model.samplerate
    audio, _ = sf.read(str(stereo_wav), dtype="float32", always_2d=True)
    wav = torch.from_numpy(audio.T).contiguous()
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)
    ref = wav.mean(0)
    wav_n = (wav - ref.mean()) / (ref.std() + 1e-8)
    if progress:
        progress("Demucsで分離中（数分）…")
    with torch.no_grad():
        out = apply_model(model, wav_n[None], device="cpu", shifts=0,
                          split=True, overlap=0.25, progress=False, num_workers=0)[0]
    out = out * ref.std() + ref.mean()
    vocal = out[vidx]
    inst = sum(out[j] for j in range(len(sources)) if j != vidx)
    return (vocal.T.cpu().numpy().astype(np.float32),
            inst.T.cpu().numpy().astype(np.float32), sr)


def separate_karaoke(input_wav, out_dir, model_filename, progress=None):
    """input_wav を リード/ハモリ に分離。(lead_path, harmony_path) を返す。"""
    ensure_ffmpeg_on_path()
    out_dir = Path(out_dir)
    sep = _new_separator(out_dir)
    if progress:
        progress("ハモリ分離モデルを読み込み中…")
    sep.load_model(model_filename=model_filename)
    if progress:
        progress("リード/ハモリを分離中…（roformerはCPUだと数分かかります）")
    outs = sep.separate(str(input_wav))
    lead = harmony = None
    for f in outs:
        if "(Vocals)" in f:
            lead = out_dir / Path(f).name
        elif "(Instrumental)" in f:
            harmony = out_dir / Path(f).name
    return lead, harmony

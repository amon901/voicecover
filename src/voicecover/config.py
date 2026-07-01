"""config.py — パスとランタイム定数。すべて環境変数で差し替え可能。

データ保存先は VOICECOVER_DATA（既定: <repo>/data）。
データ置き場やマシンを移すときは、この env を変えるだけでコードは変えない。
"""
from __future__ import annotations

import os
from pathlib import Path

import imageio_ffmpeg

# repo root … このファイルは src/voicecover/config.py → 3つ上が repo root
REPO_ROOT = Path(__file__).resolve().parents[2]


def _env_path(name: str, default: Path) -> Path:
    v = os.environ.get(name)
    return Path(v).expanduser() if v else default


# ── データ（実行時に生成される。git管理しない）──────────────────
DATA_DIR = _env_path("VOICECOVER_DATA", REPO_ROOT / "data")

DATASET = DATA_DIR / "dataset"                 # 声学習データ（話者=フォルダ）
COVER_SRC = DATA_DIR / "cover_src"             # カバー元の曲（アップロード/取り込み）
COVER_WORK = DATA_DIR / "cover_work"           # 曲ごとの作業（vocal/inst/converted/convert.json）
COVER_OUT = DATA_DIR / "cover_out"             # 完成カバー
MODEL_DIR = DATA_DIR / "model"                 # Colabから取り込んだ学習済みモデル（話者=フォルダ）
SEPARATOR_CACHE = DATA_DIR / "separator_cache"  # audio-separator のモデルキャッシュ
TORCH_CACHE = DATA_DIR / "torch_cache"          # Demucs(torch hub) のモデルキャッシュ
UPLOADS = DATA_DIR / "uploads"                 # アップロードの一時置き場
COLAB_CONFIG_PATH = DATA_DIR / "colab_config.json"  # Colab接続設定（URL/APIキー）

for _d in (DATASET, COVER_SRC, COVER_WORK, COVER_OUT, MODEL_DIR, SEPARATOR_CACHE,
           TORCH_CACHE, UPLOADS):
    _d.mkdir(parents=True, exist_ok=True)

# Demucs の学習済みモデルは torch hub が TORCH_HOME 配下に落とす。既定は ~/.cache
# （コンテナ再作成で消える・オフラインで失敗）なので data 配下に固定して永続化する。
# audio-separator の SEPARATOR_CACHE と揃える。既に env で指定があればそれを尊重。
os.environ.setdefault("TORCH_HOME", str(TORCH_CACHE))

# ── 配信物 ───────────────────────────────────────────────
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"   # ビルド済みReact
GUIDE_PATH = REPO_ROOT / "docs" / "COLAB_GUIDE.md"

# ── 音声処理の定数 ────────────────────────────────────────
SR = 44100
TARGET_PEAK = 10 ** (-1.5 / 20)  # -1.5 dBFS ≈ 0.841
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".webm", ".ogg", ".opus", ".aac"}

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FFMPEG_DIR = str(Path(FFMPEG).parent)  # yt-dlp / audio-separator がPATH上のffmpegを使うため

# ハモリ分離(Karaoke)モデル: UIの選択肢 → 実モデル名
KARAOKE_MODELS = {
    "none": None,
    "fast": "UVR_MDXNET_KARA_2.onnx",
    "balanced": "6_HP-Karaoke-UVR.pth",
    "best": "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt",
}
# 学習データ用の高精度ボーカル抽出モデル（BS-Roformer, SDR 12.98）
VOCAL_ROFORMER_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"

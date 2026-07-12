# VoiceCover アプリ本体（FastAPI backend + ビルド済みフロントを同梱）。
# GPU 学習/変換は Colab に外注するため、ここは CPU 版 torch でイメージを絞る。

# ---- stage 1: フロントをビルド（Vite → frontend/dist） ----
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build          # → /web/dist

# ---- stage 2: Python アプリ ----
FROM python:3.12-slim AS app

# ffmpeg は yt-dlp / audio-separator が PATH 上で使う（imageio-ffmpeg 同梱とは別に入れておく）
RUN apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU 版 torch/torchaudio を先に入れる（GPU は Colab 外注なので CUDA 版は不要＝数GB削減）。
# 後段の `pip install -e .` は torch>=2.1 を要求するが、この CPU 版が満たすので再取得しない。
RUN pip install --no-cache-dir torch torchaudio --index-url https://download.pytorch.org/whl/cpu

# 依存解決 → アプリ本体。demucs の依存 diffq 等は C 拡張のコンパイルに gcc が要るので、
# build-essential を一時的に入れて pip install し、同じレイヤーで削除してイメージを絞る。
COPY pyproject.toml ./
COPY src/ ./src/
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && pip install --no-cache-dir -e . \
    && apt-get purge -y --auto-remove build-essential \
    && rm -rf /var/lib/apt/lists/*

# ビルド済みフロントを配置（main.py が frontend/dist を StaticFiles で配信）
COPY --from=web /web/dist ./frontend/dist

ENV VOICECOVER_DATA=/data

# root で動かさない（コンテナ侵害時の影響を限定）。/app と /data を非root所有にする。
RUN useradd -m -u 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data
USER appuser

EXPOSE 8000

# 0.0.0.0 で待受（コンテナ外からアクセスできるように）
CMD ["python", "-m", "uvicorn", "voicecover.main:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]

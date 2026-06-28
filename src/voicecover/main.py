"""main.py — VoiceCover Studio の FastAPI アプリ。

起動例（リポジトリ直下で）:
  python -m uvicorn voicecover.main:app --app-dir src --host 127.0.0.1 --port 8000
  （scripts/start.ps1 が面倒を見る）
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .api import colab, cover, jobs, misc, speakers

app = FastAPI(title="VoiceCover Studio")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


# /api/* のレスポンスをブラウザにキャッシュさせない（一覧の更新が即反映されるように）
@app.middleware("http")
async def add_no_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


for r in (speakers.router, cover.router, colab.router, jobs.router, misc.router):
    app.include_router(r)


# フロント静的配信（build後）。ルータの後にマウントする。
if config.FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(config.FRONTEND_DIST), html=True), name="static")

"""main.py — VoiceCover Studio の FastAPI アプリ。

起動例（リポジトリ直下で）:
  python -m uvicorn voicecover.main:app --app-dir src --host 127.0.0.1 --port 8000
  （scripts/start.ps1 が面倒を見る）
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import colab, cover, jobs, misc, speakers

# 同一オリジン配信（フロントは StaticFiles / dev は Vite プロキシ）なので CORS は付けない。
# ブラウザから直接叩けるAPIを他オリジンへ開放しないことで、悪意あるサイトからの誘導呼び出しを防ぐ。
app = FastAPI(title="VoiceCover Studio")


# ユーザー入力由来の ValueError（不正な名前/範囲外パス等）は 500 ではなく 400 にする。
# 例外メッセージには入力値が含まれ得るため、そのままは返さず固定文言にする。
@app.exception_handler(ValueError)
async def _value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": "不正な入力です"})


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

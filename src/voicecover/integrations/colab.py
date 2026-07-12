"""integrations/colab.py — ローカルアプリ ↔ Colab(Applio API) の橋渡し。

設定(URL / api_key)を保存し、学習・声変換を Colab に投げて結果を取り込む。
Google Drive は使わず、すべて HTTP で直接やり取りする。

Colab 側は notebooks/voicecover_colab.ipynb の「② APIサーバー」セルが提供する:
  GET  /                  … 稼働確認 {ok, gpu}
  POST /train             … 録音zip → 学習 → job
  GET  /model/{job}       … 学習済み .pth/.index を zip でDL
  POST /upload_model      … モデルを別セッションへ送り直す
  POST /infer             … vocal.wav → 声変換 → job
  GET  /result/{job}      … 変換後 wav をDL
  GET  /status/{job}      … 進捗
"""
from __future__ import annotations

import io
import json
import shutil
import time
import zipfile
from pathlib import Path

import requests

from .. import config

# (colab_url, speaker) -> このプロセスで既に Colab へモデルを送ったか
_uploaded: set[tuple[str, str]] = set()


# ── 設定 ───────────────────────────────────────────────
def get_config() -> dict:
    if config.COLAB_CONFIG_PATH.exists():
        try:
            cfg = json.loads(config.COLAB_CONFIG_PATH.read_text(encoding="utf-8"))
            return {"colab_url": cfg.get("colab_url", ""), "api_key": cfg.get("api_key", "")}
        except Exception:
            pass
    return {"colab_url": "", "api_key": ""}


def set_config(colab_url: str, api_key: str) -> dict:
    # api_key が空で送られた場合は「変更しない」= 既存キーを保持する。
    # （フロントは保存済みキーを取得できない仕様のため、空=据え置きとして扱う）
    key = (api_key or "").strip()
    if not key:
        key = get_config().get("api_key", "")
    cfg = {"colab_url": (colab_url or "").strip().rstrip("/"), "api_key": key}
    config.COLAB_CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    return public_config()


def public_config() -> dict:
    """UI へ返す設定。api_key（合言葉）は秘匿し、設定済みかどうかだけ返す。"""
    cfg = get_config()
    return {"colab_url": cfg.get("colab_url", ""), "has_api_key": bool(cfg.get("api_key"))}


def _cfg() -> dict:
    cfg = get_config()
    if not cfg.get("colab_url"):
        raise RuntimeError("Colab URL が未設定です（設定ページで入力してください）")
    return cfg


def _headers(cfg: dict) -> dict:
    # ngrok-skip-browser-warning: 無料ngrokの警告ページ(ERR_NGROK_6024)を回避
    return {"X-API-Key": cfg.get("api_key", ""), "ngrok-skip-browser-warning": "true"}


# トンネル(ngrok)やColabの一時的な瞬断で出る通信例外。数回までは再試行する。
_TRANSIENT = (
    requests.exceptions.ConnectionError,
    requests.exceptions.ChunkedEncodingError,
    requests.exceptions.Timeout,
)


def _get_retry(url: str, *, headers: dict, timeout: int, tries: int = 5,
               progress=None, label: str = "") -> requests.Response:
    """GET を瞬断に強くする。一時的な接続エラーは指数バックオフで再試行。"""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=headers, timeout=timeout)
            r.raise_for_status()
            return r
        except _TRANSIENT as e:
            last = e
            wait = min(2 ** i, 15)
            if progress:
                progress(f"{label}: 接続が一時的に途切れました。再接続中…({i + 1}/{tries})")
            time.sleep(wait)
    raise RuntimeError(
        "Colabとの接続が安定しません。Colabのタブが開いたままか、②セルが動作中か確認してください"
    ) from last


# ── 稼働確認 ─────────────────────────────────────────────
def health() -> dict:
    cfg = _cfg()
    r = requests.get(cfg["colab_url"] + "/", headers=_headers(cfg), timeout=20)
    r.raise_for_status()
    return r.json()


# ── 進捗ポーリング ────────────────────────────────────────
def _poll(cfg: dict, job: str, progress, label: str) -> dict:
    while True:
        time.sleep(3)
        try:
            r = _get_retry(f"{cfg['colab_url']}/status/{job}", headers=_headers(cfg),
                           timeout=30, progress=progress, label=label)
        except requests.exceptions.HTTPError as e:
            # /status が 404 = Colabが再起動してジョブを忘れた（②セル再実行など）。
            if e.response is not None and e.response.status_code == 404:
                raise RuntimeError(
                    "Colabが再起動され、実行中のジョブが失われました。"
                    "処理中は②セルを再実行しないでください。もう一度実行してください"
                ) from e
            raise
        st = r.json()
        msg = st.get("message", "")
        if progress:
            progress(f"{label}: {msg}")
        status = st.get("status")
        if status == "done":
            return st
        if status == "error":
            raise RuntimeError(f"Colab側エラー: {msg}")


# ── モデル(ローカル) ──────────────────────────────────────
def list_models() -> list[dict]:
    out = []
    for d in sorted(p for p in config.MODEL_DIR.iterdir() if p.is_dir()):
        if list(d.glob("*.pth")):
            out.append({"speaker": d.name})
    return out


def _build_model_zip(speaker: str) -> io.BytesIO:
    d = config.MODEL_DIR / speaker
    files = list(d.glob("*.pth")) + list(d.glob("*.index"))
    if not files:
        raise RuntimeError(f"ローカルに学習済みモデルがありません: {speaker}（先に学習を）")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, arcname=f.name)
    buf.seek(0)
    return buf


def _upload_model(cfg: dict, speaker: str, progress) -> None:
    if progress:
        progress("モデルをColabへ用意中…")
    buf = _build_model_zip(speaker)
    r = requests.post(f"{cfg['colab_url']}/upload_model", headers=_headers(cfg),
                      files={"file": (f"{speaker}_model.zip", buf, "application/zip")},
                      data={"model_name": speaker}, timeout=600)
    r.raise_for_status()
    _uploaded.add((cfg["colab_url"], speaker))


def _ensure_model(cfg: dict, speaker: str, progress) -> None:
    if (cfg["colab_url"], speaker) not in _uploaded:
        _upload_model(cfg, speaker, progress)


# ── 学習 ───────────────────────────────────────────────
def train_remote(speaker: str, sample_rate: int = 40000, total_epoch: int = 300,
                 batch_size: int = 8, progress=None) -> dict:
    cfg = _cfg()
    sp_dir = config.DATASET / speaker
    wavs = sorted(sp_dir.glob("*.wav"))
    if not wavs:
        raise RuntimeError(f"話者 {speaker} に音声がありません")

    if progress:
        progress("データセットをzip化中…")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for w in wavs:
            z.write(w, arcname=w.name)
    buf.seek(0)

    if progress:
        progress("Colabへアップロード中…")
    r = requests.post(f"{cfg['colab_url']}/train", headers=_headers(cfg),
                      files={"file": (f"{speaker}.zip", buf, "application/zip")},
                      data={"model_name": speaker, "sample_rate": str(sample_rate),
                            "total_epoch": str(total_epoch), "batch_size": str(batch_size)},
                      timeout=600)
    r.raise_for_status()
    job = r.json()["job"]

    _poll(cfg, job, progress, "学習")

    if progress:
        progress("学習済みモデルをダウンロード中…")
    rm = _get_retry(f"{cfg['colab_url']}/model/{job}", headers=_headers(cfg),
                    timeout=600, progress=progress, label="学習")
    out_dir = config.MODEL_DIR / speaker
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(rm.content)) as z:
        z.extractall(out_dir)
    _uploaded.add((cfg["colab_url"], speaker))  # 学習直後はColabにモデルがある

    pth = next(iter(out_dir.glob("*.pth")), None)
    idx = next(iter(out_dir.glob("*.index")), None)
    return {"speaker": speaker, "pth": pth.name if pth else None,
            "index": idx.name if idx else None}


# ── 声変換 ─────────────────────────────────────────────
def _start_infer(cfg: dict, song: str, speaker: str, pitch: int,
                 index_rate: float, protect: float, volume_envelope: float) -> str:
    vocal = config.COVER_WORK / song / "vocal.wav"
    if not vocal.exists():
        raise RuntimeError(f"vocal.wav がありません（先に分離してください）: {song}")
    with open(vocal, "rb") as f:
        r = requests.post(f"{cfg['colab_url']}/infer", headers=_headers(cfg),
                          files={"file": ("vocal.wav", f, "audio/wav")},
                          data={"model_name": speaker, "pitch": str(pitch),
                                "index_rate": str(index_rate), "protect": str(protect),
                                "volume_envelope": str(volume_envelope)},
                          timeout=600)
    r.raise_for_status()
    return r.json()["job"]


def convert_remote(song: str, speaker: str, pitch: int = 0, index_rate: float = 0.7,
                   protect: float = 0.4, volume_envelope: float = 0.25, progress=None) -> dict:
    cfg = _cfg()
    _ensure_model(cfg, speaker, progress)

    if progress:
        progress("ボーカルをColabへ送信中…")
    job = _start_infer(cfg, song, speaker, pitch, index_rate, protect, volume_envelope)
    try:
        _poll(cfg, job, progress, "変換")
    except RuntimeError as e:
        # Colabのセッションが変わってモデルが無い等。一度だけ送り直してリトライ。
        if "無い" in str(e) or "not" in str(e).lower():
            _upload_model(cfg, speaker, progress)
            job = _start_infer(cfg, song, speaker, pitch, index_rate, protect, volume_envelope)
            _poll(cfg, job, progress, "変換")
        else:
            raise

    if progress:
        progress("変換結果をダウンロード中…")
    rr = _get_retry(f"{cfg['colab_url']}/result/{job}", headers=_headers(cfg),
                    timeout=600, progress=progress, label="変換")
    out = config.COVER_WORK / song / "converted_vocal.wav"
    out.write_bytes(rr.content)
    return {"song": song, "file": "converted_vocal.wav"}

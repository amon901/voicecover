"""api/colab.py — 学習・声変換を Colab GPU で自動実行するエンドポイント。"""
from __future__ import annotations

from fastapi import APIRouter, Form, HTTPException

from ..integrations import colab
from ..services import cover as cover_svc
from ..jobs import enqueue

router = APIRouter(tags=["colab"])


@router.get("/api/colab/config")
def colab_config_get():
    # api_key（合言葉）は返さない。設定済みかどうか(has_api_key)だけ返す。
    return colab.public_config()


@router.post("/api/colab/config")
def colab_config_set(colab_url: str = Form(...), api_key: str = Form("")):
    return colab.set_config(colab_url, api_key)


@router.get("/api/colab/health")
def colab_health():
    try:
        return {"ok": True, **colab.health()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e))


@router.get("/api/colab/models")
def colab_models():
    return colab.list_models()


@router.post("/api/colab/train")
def colab_train(speaker: str = Form(...), sample_rate: int = Form(40000),
                total_epoch: int = Form(300), batch_size: int = Form(8)):
    # DB キューに積んで即返す。実行はワーカー（voicecover.worker）が行う。
    return {"job": enqueue("train", {"speaker": speaker, "sample_rate": sample_rate,
                                     "total_epoch": total_epoch, "batch_size": batch_size})}


@router.post("/api/colab/convert")
def colab_convert(song: str = Form(...), speaker: str = Form(...), pitch: int = Form(0),
                  index_rate: float = Form(0.7), protect: float = Form(0.4),
                  volume_envelope: float = Form(0.25)):
    cover_svc.save_convert_settings(song, speaker=speaker, pitch=pitch, index_rate=index_rate,
                                    protect=protect, volume_envelope=volume_envelope)
    return {"job": enqueue("convert", {"song": song, "speaker": speaker, "pitch": pitch,
                                       "index_rate": index_rate, "protect": protect,
                                       "volume_envelope": volume_envelope})}

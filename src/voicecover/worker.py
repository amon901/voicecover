"""worker.py — DB ジョブキューを監視し、queued ジョブを1件ずつ実行するワーカー。

  python -m voicecover.worker           # 常駐（ポーリングし続ける／Docker のワーカー用）
  python -m voicecover.worker --once    # queued を空にして終了（Cron/タスクスケジューラ用）

app（FastAPI）とは別プロセス。同じ DB と data/ を共有する。app は enqueue で
ジョブを積むだけで即返し、実際の重い処理（学習/変換/分離）はここが行う。

単一ワーカー前提。複数レプリカで動かす場合は、reap で再投入されたジョブを古い
ワーカーが上書きしないよう、claim トークン方式（claim 時に採番し complete/fail で
照合）への拡張が必要（現状は complete/fail/set_message の status='running' ガードで
単一ワーカー時の取りこぼしのみ防いでいる）。
"""
from __future__ import annotations

import argparse
import threading
import time
import traceback

from . import config  # noqa: F401  data ディレクトリ生成・TORCH_HOME 設定の副作用のため
from .jobs import db as jobq
from .integrations import colab
from .services import cover as cover_svc

MAX_ATTEMPTS = 1        # 実行を試みる最大回数（1 = 再試行しない）。通信断は colab 側で吸収
POLL_SECONDS = 3.0
REAP_EVERY = 20         # 何回のポーリングごとに stale ジョブを回収するか
HEARTBEAT_SECONDS = 30  # 実行中に updated_at を進める間隔（reap の誤判定を防ぐ）


def _handle(job: dict):
    """ジョブ種別ごとに対応する処理を呼ぶ。progress は DB のメッセージ更新に流す。"""
    t = job["type"]
    p = job["payload"] or {}

    def progress(msg):
        # 進捗更新の失敗で本処理(GPU/分離)を止めない（DB 瞬断でジョブを落とさない）
        try:
            jobq.set_message(job["id"], msg)
        except Exception:
            pass

    if t == "train":
        return colab.train_remote(
            p["speaker"],
            sample_rate=p.get("sample_rate", 40000),
            total_epoch=p.get("total_epoch", 300),
            batch_size=p.get("batch_size", 8),
            progress=progress,
        )
    if t == "convert":
        return colab.convert_remote(
            p["song"], p["speaker"],
            pitch=p.get("pitch", 0),
            index_rate=p.get("index_rate", 0.7),
            protect=p.get("protect", 0.4),
            volume_envelope=p.get("volume_envelope", 0.25),
            progress=progress,
        )
    if t == "separate":
        return cover_svc.separate_cover(
            p["file"], karaoke_model=p.get("karaoke_model"), progress=progress,
        )
    # import_voice / mix は現状ワーカー未対応（これらを enqueue する API も無い）。
    # 将来これらをバッチ化するときはここに分岐を追加し、jobs/db.py の JOB_TYPES と揃える。
    raise RuntimeError(f"このワーカーが未対応のジョブ種別です: {t}")


def run_once() -> bool:
    """queued を1件処理する。処理したら True、キューが空なら False。"""
    job = jobq.claim_next()
    if not job:
        return False
    jid = job["id"]

    # 実行中、別スレッドで定期ハートビート。長時間・無進捗の処理（CPU Demucs 等）でも
    # updated_at が進み続けるので、生きているジョブを reap_stale が誤って再投入しない。
    stop = threading.Event()

    def _beat():
        while not stop.wait(HEARTBEAT_SECONDS):
            try:
                jobq.heartbeat(jid)
            except Exception:
                pass

    hb = threading.Thread(target=_beat, daemon=True)
    hb.start()
    try:
        result = _handle(job)
        jobq.complete(jid, result)
        print(f"[worker] done {job['type']} {jid}", flush=True)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        jobq.fail(jid, str(e), max_attempts=MAX_ATTEMPTS)
        print(f"[worker] error {job['type']} {jid}: {e}", flush=True)
    finally:
        stop.set()
    return True


def loop() -> None:
    print("[worker] started. polling jobs...", flush=True)
    # 起動時に、前回の異常終了で running のまま残ったジョブを回収する
    jobq.reap_stale(max_attempts=MAX_ATTEMPTS)
    i = 0
    while True:
        worked = False
        try:
            worked = run_once()
            i += 1
            if i % REAP_EVERY == 0:
                back = jobq.reap_stale(max_attempts=MAX_ATTEMPTS)
                if back:
                    print(f"[worker] reaped {back} stale job(s)", flush=True)
        except Exception:  # DB 断など。落とさず次のポーリングへ
            traceback.print_exc()
        if not worked:
            time.sleep(POLL_SECONDS)


def main() -> None:
    ap = argparse.ArgumentParser(description="VoiceCover job worker")
    ap.add_argument("--once", action="store_true",
                    help="queued を空にして終了（Cron/タスクスケジューラ用）")
    args = ap.parse_args()
    if args.once:
        # Cron 運用では常駐 reap が居ないので、まず前回の running 残りを回収してから処理する
        jobq.reap_stale(max_attempts=MAX_ATTEMPTS)
        n = 0
        while run_once():
            n += 1
        print(f"[worker] processed {n} job(s).", flush=True)
    else:
        loop()


if __name__ == "__main__":
    main()

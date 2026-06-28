"""jobs/queue.py — 長時間処理を別スレッドで実行し進捗を保持する（in-memory）。

フロントは GET /api/jobs/{id} をポーリングして status/message を表示する。
"""
from __future__ import annotations

import threading
import traceback

_jobs: dict[str, dict] = {}
_counter = 0
_lock = threading.Lock()


def _new_id() -> str:
    global _counter
    with _lock:
        _counter += 1
        return f"job{_counter}"


def run_job(fn, *args, **kwargs) -> str:
    """fn を別スレッドで実行。fn は progress(msg) コールバックを受け取れること。"""
    jid = _new_id()
    _jobs[jid] = {"status": "running", "message": "開始しています…", "result": None, "error": None}

    def progress(msg: str) -> None:
        _jobs[jid]["message"] = msg

    def target() -> None:
        try:
            result = fn(*args, progress=progress, **kwargs)
            _jobs[jid].update(status="done", message="完了しました", result=result)
        except Exception as e:  # noqa: BLE001
            _jobs[jid].update(status="error", error=str(e), message=f"エラー: {e}")
            traceback.print_exc()

    threading.Thread(target=target, daemon=True).start()
    return jid


def get_job(jid: str) -> dict | None:
    return _jobs.get(jid)

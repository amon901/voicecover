"""jobs — 長時間処理のバックグラウンド実行。

- enqueue(): DB(jobs テーブル)にジョブを積むだけで即返す。実行は別プロセスの
  ワーカー（voicecover.worker）が SKIP LOCKED で取り出して行う（＝バッチ処理）。
  学習/変換/分離はこちら。ブラウザを閉じても実行は続く。
- run_job(): 旧来の in-memory スレッド実行。DB を必要としない軽い処理や、
  jobs.type に無い処理（YouTube 取り込み）に残している。

get_job() はどちらのジョブ ID でも状態を返す（DB=uuid / in-memory="job<n>"）。
"""
from .db import enqueue
from .queue import get_job as _get_job_mem, run_job
from . import db as _db


def get_job(jid: str):
    # in-memory の ID は "job<連番>"、DB の ID は uuid。前者はそのまま、後者は DB を引く。
    if jid.startswith("job"):
        return _get_job_mem(jid)
    return _db.get(jid)


__all__ = ["run_job", "get_job", "enqueue"]

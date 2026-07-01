"""jobs/db.py — DB 永続ジョブキュー（voicecover_db の jobs テーブル）。

API は enqueue() でジョブを積むだけで即返す（＝バッチ投入）。実際の実行は
別プロセスのワーカー（voicecover.worker）が claim_next() で 1 件ずつ取り出して行う。

取り出しは PostgreSQL の `FOR UPDATE SKIP LOCKED`。進捗更新・complete・fail は
`status='running'` を条件にし、reap で再投入された後の古いワーカーによる上書きを防ぐ
（単一ワーカー前提。複数ワーカーで厳密に守るには claim トークン方式が必要）。
"""
from __future__ import annotations

import json

from sqlalchemy import text

from voicecover_db.engine import session_scope

# jobs.type の CHECK 制約（0001_init）と一致させる
JOB_TYPES = ("import_voice", "train", "separate", "convert", "mix")


def enqueue(job_type: str, payload: dict, *, priority: int = 100,
            user_id: str | None = None) -> str:
    """ジョブを queued で1件積み、job_id(uuid 文字列) を返す。

    冪等: 同一 type かつ同一 payload の未完了(queued/running)ジョブが既にあれば、
    新規に積まず既存の job_id を返す（ボタン連打・再送信での二重実行を防ぐ）。
    """
    if job_type not in JOB_TYPES:
        raise ValueError(f"未対応のジョブ種別: {job_type}")
    payload_json = json.dumps(payload, ensure_ascii=False, default=str)
    with session_scope() as db:
        existing = db.execute(text("""
            SELECT id FROM jobs
             WHERE type = :type
               AND status IN ('queued', 'running')
               AND payload = CAST(:payload AS jsonb)
             ORDER BY queued_at
             LIMIT 1
        """), {"type": job_type, "payload": payload_json}).scalar()
        if existing:
            return str(existing)
        jid = db.execute(text("""
            INSERT INTO jobs (type, payload, priority, user_id, status, message)
            VALUES (:type, CAST(:payload AS jsonb), :priority,
                    CAST(:user_id AS uuid), 'queued', :message)
            RETURNING id
        """), {
            "type": job_type, "payload": payload_json, "priority": priority,
            "user_id": user_id, "message": "受付しました（順番待ち）",
        }).scalar_one()
    return str(jid)


def claim_next() -> dict | None:
    """queued を優先度→投入順で1件、原子的に running にして返す（SKIP LOCKED）。無ければ None。"""
    with session_scope() as db:
        row = db.execute(text("""
            WITH cte AS (
              SELECT id FROM jobs
               WHERE status = 'queued'
               ORDER BY priority DESC, queued_at
               LIMIT 1
               FOR UPDATE SKIP LOCKED
            )
            UPDATE jobs
               SET status = 'running', started_at = now(),
                   attempts = attempts + 1, message = '実行中…'
              FROM cte
             WHERE jobs.id = cte.id
            RETURNING jobs.id, jobs.type, jobs.payload, jobs.attempts
        """)).mappings().first()
    if not row:
        return None
    return {"id": str(row["id"]), "type": row["type"],
            "payload": row["payload"] or {}, "attempts": row["attempts"]}


def heartbeat(job_id: str) -> None:
    """実行中ジョブの生存印（updated_at を進める）。

    長時間・無進捗の処理（CPU Demucs 分離など）でも reap_stale に「死んだ」と
    誤判定されないよう、ワーカーが実行中に一定間隔で呼ぶ。
    """
    with session_scope() as db:
        db.execute(text("""
            UPDATE jobs SET updated_at = now()
             WHERE id = CAST(:id AS uuid) AND status = 'running'
        """), {"id": job_id})


def set_message(job_id: str, message: str) -> None:
    """実行中の進捗メッセージを更新（running のジョブのみ）。"""
    with session_scope() as db:
        db.execute(text("""
            UPDATE jobs SET message = :m
             WHERE id = CAST(:id AS uuid) AND status = 'running'
        """), {"m": (message or "")[:2000], "id": job_id})


def complete(job_id: str, result) -> None:
    """成功。status='running' の間のみ done にする（reap 後の古いワーカーの上書きを防ぐ）。"""
    with session_scope() as db:
        db.execute(text("""
            UPDATE jobs
               SET status = 'done', message = '完了しました',
                   result = CAST(:r AS jsonb), error = NULL, finished_at = now()
             WHERE id = CAST(:id AS uuid) AND status = 'running'
        """), {"r": json.dumps(result, ensure_ascii=False, default=str), "id": job_id})


def fail(job_id: str, error: str, *, max_attempts: int = 1) -> None:
    """失敗。attempts < max_attempts なら queued に戻して再試行、そうでなければ error。

    running のジョブのみ対象。再試行に戻す場合は error 列を書き換えず据え置き
    （最終的に error 化するときだけメッセージを保存する）。
    """
    with session_scope() as db:
        db.execute(text("""
            UPDATE jobs
               SET status  = CASE WHEN attempts < :mx THEN 'queued' ELSE 'error' END,
                   error   = CASE WHEN attempts < :mx THEN error ELSE :e END,
                   message = CASE WHEN attempts < :mx THEN '再試行待ち…' ELSE :e END,
                   started_at  = CASE WHEN attempts < :mx THEN NULL ELSE started_at END,
                   finished_at = CASE WHEN attempts < :mx THEN NULL ELSE now() END
             WHERE id = CAST(:id AS uuid) AND status = 'running'
        """), {"mx": max_attempts, "e": (error or "")[:2000], "id": job_id})


def get(job_id: str) -> dict | None:
    """フロント互換の状態 dict を返す（in-memory 版 get_job と同じ形）。

    不正な job_id（uuid でない文字列など）は例外にせず None を返す
    → API 層はそのまま 404 にできる。
    """
    try:
        with session_scope() as db:
            r = db.execute(text("""
                SELECT status, message, result, error
                  FROM jobs WHERE id = CAST(:id AS uuid)
            """), {"id": job_id}).mappings().first()
    except Exception:  # 無効な uuid 形式など
        return None
    if not r:
        return None
    return {"status": r["status"], "message": r["message"],
            "result": r["result"], "error": r["error"]}


def reap_stale(timeout_minutes: int = 30, max_attempts: int = 1) -> int:
    """running のまま生存印(updated_at)が途絶えたジョブを回収する（ワーカー異常終了対策）。

    再試行上限(max_attempts)に達していれば error に落とし、未達なら queued に戻す。
    これにより「毎回落ちる/固まるジョブが reap→再投入を無限反復する」のを防ぐ。
    戻した/落とした件数を返す。
    """
    with session_scope() as db:
        n = db.execute(text("""
            UPDATE jobs
               SET status  = CASE WHEN attempts >= :mx THEN 'error' ELSE 'queued' END,
                   message = CASE WHEN attempts >= :mx
                                  THEN '中断（再試行上限に到達）'
                                  ELSE '中断のため再投入しました' END,
                   error   = CASE WHEN attempts >= :mx
                                  THEN '中断（再試行上限に到達）' ELSE error END,
                   started_at  = CASE WHEN attempts >= :mx THEN started_at ELSE NULL END,
                   finished_at = CASE WHEN attempts >= :mx THEN now() ELSE NULL END
             WHERE status = 'running'
               AND updated_at < now() - make_interval(mins => :t)
        """), {"t": timeout_minutes, "mx": max_attempts}).rowcount
    return n or 0

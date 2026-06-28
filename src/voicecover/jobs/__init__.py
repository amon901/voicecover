"""jobs — 長時間処理のバックグラウンド実行。

現状は in-memory（プロセス内）。将来は voicecover_db の jobs テーブルで永続化する
（docs/PLAN_marketplace.md の段階ロードマップ参照）。
"""
from .queue import get_job, run_job

__all__ = ["run_job", "get_job"]

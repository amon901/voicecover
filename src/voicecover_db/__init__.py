"""voice_cover.db — 独立したデータ層パッケージ。

設計の約束（重要）:
  このパッケージは外部に対して「DATABASE_URL（接続文字列）だけ」に依存する。
  → 将来 DB を別サーバーへ分離するときは、接続文字列のホストを変えるだけでよい
    （このパッケージのコードは一切変更しない）。
  → API / ワーカーへ分割しても、両者が voice_cover.db を import して共有する。

副作用を避けるため、本 __init__ では重い import（engine 生成など）を行わない。
アプリ側は必要に応じて以下を import する:
    from voice_cover.db.engine import session_scope, get_engine
    from voice_cover.db.base import Base
"""

__all__ = ["__version__"]
__version__ = "0.1.0"

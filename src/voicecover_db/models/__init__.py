"""models/ — ORM モデル置き場。

MVP時点ではスキーマの正本は手書きマイグレーション(migrations/versions/0001_init.py)。
ここには、アプリ層（API/ワーカー）を作るタイミングで、テーブルごとに1ファイルで
ORMモデルを追加していく（例: user.py, voice_model.py ...）。

Alembic の env.py はこのパッケージを import するので、モデルを足したら
このファイルで re-export して Base.metadata に登録すること。

例:
    from .user import User
    from .voice_model import VoiceModel
    __all__ = ["User", "VoiceModel", ...]
"""
from __future__ import annotations

from ..base import Base  # noqa: F401  (Base.metadata を env.py から参照させる)

__all__: list[str] = []

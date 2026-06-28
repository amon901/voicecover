"""base.py — 全 ORM モデルの宣言ベース。

命名規約(naming_convention)を固定することで、制約・索引の名前が安定し、
将来 Alembic の autogenerate を使ったときに差分が暴れない。

※MVP時点では「スキーマの正本」は手書きマイグレーション(0001_init.py)。
  ORM モデルはアプリ層を作るタイミングで models/ 配下に追加していく。
"""
from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)

"""Alembic 実行環境。接続URLは voicecover_db.config から動的に取得する。"""
from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# src を import path に入れ、`voicecover_db.*` を import 可能にする。
#   env.py = src/voicecover_db/migrations/env.py
#   parents[0]=migrations [1]=voicecover_db [2]=src
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from voicecover_db.base import Base  # noqa: E402
from voicecover_db.config import get_database_url  # noqa: E402
import voicecover_db.models  # noqa: E402,F401  (モデルを Base.metadata に登録)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# autogenerate の比較対象。MVPでは 0001 は手書きなので空でも問題ない。
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section) or {}
    section["sqlalchemy.url"] = get_database_url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

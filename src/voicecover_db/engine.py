"""engine.py — SQLAlchemy エンジンとセッションの生成。

エンジンは遅延初期化（最初に必要になったとき作る）。
import しただけでDB接続を要求しないので、設定が無い環境でも import 自体は安全。
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import ECHO, get_database_url

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """プロセス内で共有するエンジンを返す（遅延生成）。"""
    global _engine
    if _engine is None:
        _engine = create_engine(
            get_database_url(),
            echo=ECHO,
            pool_pre_ping=True,   # 切断済みコネクションを自動で検知・再接続（DB分離時に効く）
            future=True,
        )
    return _engine


def get_sessionmaker() -> sessionmaker[Session]:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )
    return _SessionLocal


@contextmanager
def session_scope() -> Iterator[Session]:
    """トランザクション境界つきのセッション。

        with session_scope() as db:
            db.add(obj)
        # 正常なら commit、例外なら rollback、最後に必ず close
    """
    db = get_sessionmaker()()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def ping() -> bool:
    """DBへ到達できるかを確認する（ヘルスチェック用）。"""
    with get_engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    return True

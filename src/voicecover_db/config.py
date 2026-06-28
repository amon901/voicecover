"""config.py — DB 接続設定。

このモジュールの責務は「接続文字列(DATABASE_URL)を組み立てて返す」ことだけ。
ホスト/ポート/DB名/ユーザー/パスワードはすべて環境変数から読む。

  ローカル開発: 同ディレクトリの .env を読む（python-dotenv）。
  本番:         実環境変数（OS/コンテナ/シークレットマネージャ）を使う。.env は置かない。

★DBサーバーを別サーバーに分けるとき:
  DATABASE_URL（または PGHOST）のホスト部分を変えるだけ。コード変更は不要。
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote_plus

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv 未導入でも本番(実env)では動く
    load_dotenv = None

DB_DIR = Path(__file__).resolve().parent

# ローカル開発用の .env を読み込む（存在すれば）。本番は実環境変数が優先。
if load_dotenv is not None:
    load_dotenv(DB_DIR / ".env", override=False)

# SQLAlchemy 2.0 + psycopg(v3) を使う。psycopg3 は sync/async 両対応なので、
# 現在の同期FastAPIでも、将来の非同期化でも同じドライバを使い続けられる。
DRIVER = "postgresql+psycopg"


def get_database_url() -> str:
    """接続文字列を返す。DATABASE_URL があれば最優先、なければ PG* から組み立てる。"""
    url = os.environ.get("DATABASE_URL")
    if url:
        return url

    host = os.environ.get("PGHOST", "127.0.0.1")
    port = os.environ.get("PGPORT", "5432")
    name = os.environ.get("PGDATABASE", "voicecover")
    user = os.environ.get("PGUSER", "voicecover")
    password = os.environ.get("PGPASSWORD")
    if not password:
        raise RuntimeError(
            "DB接続情報が未設定です。voice_cover/db/.env に DATABASE_URL を設定するか、"
            "PGPASSWORD などの環境変数を設定してください（.env.example を参照）。"
        )
    # パスワード/ユーザーに @ : / 等の記号が入ってもURLが壊れないようエンコードする
    return f"{DRIVER}://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/{name}"


def is_configured() -> bool:
    """接続情報が揃っているかを例外なしで判定する（起動時チェック用）。"""
    if os.environ.get("DATABASE_URL"):
        return True
    return bool(os.environ.get("PGPASSWORD"))


# SQL ログ出力（デバッグ用）。DB_ECHO=1 で有効。
ECHO = os.environ.get("DB_ECHO", "").lower() in ("1", "true", "yes")

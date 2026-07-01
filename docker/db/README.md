# docker/db — DB の部品（初期化SQL / 接続設定）

VoiceCover の DB に関する「部品」置き場。**DB サービスの定義はルートの
[../docker-compose.local.yml](../docker-compose.local.yml)** にある（app と同じスタック）。
ここには DB を立てるのに必要な部品だけを分けて置いている。

> **本番は DB を別サーバーに置く。** 本番用 [../docker-compose.prod.yml](../docker-compose.prod.yml)
> には db サービスを置かず、アプリの `DATABASE_URL` を別ホストへ向ける。

## 中身

- `initdb/01-extensions.sql` … 初回起動時に拡張（pgcrypto / citext）を作る。
- `.env.example` … コンテナ作成用の設定（`POSTGRES_*`）。コピーして `.env` を作る。
- `.env` … 実値（gitignore 済み）。**ここの `POSTGRES_PASSWORD` が唯一のパスワード源**で、
  app コンテナもこの値で DB に接続する（二重管理なし）。

ロール `voicecover` と DB `voicecover` は、`.env` の `POSTGRES_USER` / `POSTGRES_DB` を見て
postgres イメージが初回に自動作成する（ネイティブ版
[../../src/voicecover_db/sql/bootstrap.sql](../../src/voicecover_db/sql/bootstrap.sql) 相当）。

## 使い方（ローカル）

1. 設定を作る:
   ```powershell
   Copy-Item docker/db/.env.example docker/db/.env
   # POSTGRES_PASSWORD を実値に。ポート競合時は POSTGRES_PORT=5433 等に
   ```

2. DB だけ起動 ＋ テーブル作成:
   ```powershell
   .\scripts\db.ps1 up
   .\scripts\db.ps1 migrate
   ```

3. スタック全体（app + フロント + db）を起動:
   ```powershell
   docker compose --env-file docker/db/.env -f docker-compose.local.yml up -d --build
   ```

> app をコンテナではなく venv で動かす場合だけ、接続用に
> `Copy-Item src/voicecover_db/.env.example src/voicecover_db/.env` して
> `PGPASSWORD`（= `POSTGRES_PASSWORD`）と `PGPORT`（= `POSTGRES_PORT`）を合わせる。

## コマンド早見表（`.\scripts\db.ps1 <cmd>`）

| cmd | 動作 |
|---|---|
| `up` | DB コンテナだけ起動 |
| `down` | DB 停止（データは残る） |
| `reset` | DB コンテナ＋データ削除して作り直し |
| `logs` | DB ログ |
| `psql` | コンテナ内 psql |
| `migrate` | `alembic upgrade head`（テーブル作成） |
| `status` | サービス状態 |

## ポート

ホストのネイティブ PostgreSQL が 5432 を使っていると衝突するため、既定は `POSTGRES_PORT=5433`。
コンテナ間（app→db）は内部ポート 5432 なので影響しない。ホストから psql / venv で繋ぐときだけ 5433。

## 本番（DB サーバーを別ホストにする）

1. 本番 DB サーバーで PostgreSQL を用意。
2. 初回だけ superuser で拡張を作る（`initdb/01-extensions.sql` と同じ）:
   ```sql
   CREATE EXTENSION IF NOT EXISTS pgcrypto;
   CREATE EXTENSION IF NOT EXISTS citext;
   ```
3. アプリは実環境変数で接続先を指定（本番に `.env` は置かない）:
   ```
   DATABASE_URL=postgresql+psycopg://voicecover:***@<db-host>:5432/voicecover
   ```
   → アプリのコードは無変更（[../../src/voicecover_db/config.py](../../src/voicecover_db/config.py) がホストを読むだけ）。

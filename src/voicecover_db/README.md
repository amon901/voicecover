# voice_cover/db — データ層

VoiceCover のデータ層（PostgreSQL）。**この層は単独で完結**しており、外部に対して
**`DATABASE_URL`（接続文字列）だけ**に依存する。

## 設計の約束（なぜこの構成か）

> サーバーは最初ひとつ（モノリス）で運用するが、将来 **DB だけ別サーバーに分ける**可能性がある。
> そのとき困らないように、データ層をここに独立させている。

- **接続情報は env だけ**（[config.py](config.py)）。DB を別サーバーへ移すときは
  `DATABASE_URL` のホスト部分を変えるだけ。**このパッケージのコードは一切変更しない**。
- **副作用のない import**。`import voice_cover.db` してもDB接続は発生しない（エンジンは遅延生成）。
- **API / ワーカーに分割しても共有**できる。両者が `voice_cover.db` を import して使う。
- **スキーマの正本は手書きマイグレーション**（[migrations/versions/0001_init.py](migrations/versions/0001_init.py)）。
  ORM モデルはアプリ層を作るときに [models/](models/) に1テーブル1ファイルで足していく。

## ディレクトリ

```
db/
├─ config.py        接続文字列の組み立て（DATABASE_URL / PG* を env から）
├─ engine.py        エンジン・セッション（get_engine / session_scope / ping）
├─ base.py          DeclarativeBase ＋ 命名規約
├─ models/          ORMモデル（アプリ層構築時に追加）
├─ migrations/      Alembic（env.py / versions/0001_init.py）
├─ sql/bootstrap.sql 一度だけ superuser で実行：ロール+DB+拡張
├─ alembic.ini
├─ .env.example     → コピーして .env を作る（パスワードを実値に）
└─ requirements.txt この層だけの依存
```

## セットアップ手順（ネイティブ PostgreSQL・Docker不使用）

前提: PostgreSQL 16 がインストール済みで稼働している。

1. **依存をインストール**（venv に）
   ```
   <venv>\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. **ロール・DB・拡張を作る**（一度だけ・superuser）
   アプリDB用パスワードは `-v app_password=...` で渡す（ファイルに書かない）:
   ```
   psql -U postgres -h 127.0.0.1 -v app_password='YOUR_APP_PASSWORD' -f sql/bootstrap.sql
   ```
   （`postgres` のパスワードを聞かれたら、PostgreSQLインストール時のものを入力）

3. **接続情報を設定**
   `.env` を作り、2 と同じパスワードを書く（かんたん設定はパスワードだけでよい）:
   ```
   PGPASSWORD=YOUR_APP_PASSWORD
   ```

4. **マイグレーション適用（テーブル作成）**
   ```
   cd voice_cover/db
   <venv>\Scripts\alembic.exe upgrade head
   ```

5. **確認**
   ```
   <venv>\Scripts\python.exe -c "from voice_cover.db.engine import ping; print('DB OK', ping())"
   ```

## よく使うコマンド

| やりたいこと | コマンド（`voice_cover/db` で実行） |
|---|---|
| 最新まで適用 | `alembic upgrade head` |
| 1つ戻す | `alembic downgrade -1` |
| 現在のリビジョン | `alembic current` |
| 履歴 | `alembic history` |
| 新規マイグレーション（手書き） | `alembic revision -m "add xxx"` |

## MVP のテーブル（0001_init）

`users` / `voice_models` / `datasets` / `dataset_files` / `voice_consents` /
`source_tracks` / `jobs` / `cover_jobs` / `cover_outputs` / `play_events`

詳細な設計意図は [../docs/PLAN_marketplace.md](../docs/PLAN_marketplace.md) を参照。

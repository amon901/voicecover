# VoiceCover Studio

自分の声を学習し、好きな曲のボーカルをその声に変換してカバーを作るローカルWebアプリ。
（読み上げ/Clone系=Style-Bert-VITS2 は別リポジトリ `sbv2-test/voice_clone` 側。ここは **歌声カバー専用**）

- 重い処理（声のクリーン化・分離・ミックス）は **ローカルCPU**
- 学習・声変換（GPU）は **Google Colab** に HTTP で投げる（`notebooks/voicecover_colab.ipynb`）
- アプリは **http://127.0.0.1:8000** で開く（`localhost` はDockerに当たり404になる環境がある）

## フォルダ構成

```
voicecover/
├─ src/
│  ├─ voicecover/            アプリ本体（FastAPI）
│  │  ├─ main.py             app生成・ルータ集約・フロント配信
│  │  ├─ config.py           パス/定数（env で差し替え可能）
│  │  ├─ api/                ルータ: speakers / cover / colab / jobs / misc
│  │  ├─ audio/              純粋な音声処理: io / analyze / separation / clean / mixing
│  │  ├─ services/           業務ロジック: speakers / cover
│  │  ├─ integrations/       colab（学習・声変換プロキシ）
│  │  └─ jobs/               ジョブ実行（in-memory。将来DB化）
│  └─ voicecover_db/         分離可能なデータ層（PostgreSQL / SQLAlchemy / Alembic）
├─ frontend/                 React + Vite + Tailwind
├─ notebooks/                voicecover_colab.ipynb（Colab GPUサーバー）
├─ docs/                     PLAN_marketplace.md / COLAB_GUIDE.md
├─ data/                     実行時データ（git管理外。起動時に自動生成）
│  ├─ dataset/  cover_src/  cover_work/  cover_out/  model/  separator_cache/  uploads/
│  └─ colab_config.json      Colab接続設定（設定ページから保存）
└─ scripts/                  start.ps1 / dev.ps1
```

設計の要点:
- **`core.py` の神モジュールを分解**: 音声処理は `audio/`、業務ロジックは `services/`、ルートは `api/`。
- **データは全て `data/` に集約**。`VOICECOVER_DATA` で置き場を差し替え可能。
- **`voicecover_db` は独立**。DBを別サーバーへ移すときは接続文字列のホストを変えるだけ。

## 起動

```powershell
# 1) 依存（新しくvenvを作る場合）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .

# 2) 起動（フロント未ビルドなら自動ビルド）
.\scripts\start.ps1
```

> 移行期は、既存の `..\sbv2-test\venv`（torch/demucs等が入っている）を流用できる。
> `start.ps1` は `.venv` が無ければ自動的にそれを使う。明示する場合は
> `.\scripts\start.ps1 -Python ..\sbv2-test\venv\Scripts\python.exe`

開いたら **http://127.0.0.1:8000**。

## 使い方（概要）

1. **声データ**: 自分の声を録音/アップロード → 自動でクリーン化して `dataset/<話者>/` に蓄積
2. **学習**: 「この声で学習」→ Colab(GPU)でRVCモデルを学習し `model/<話者>/` に取り込む
3. **カバー作成**: ①曲をアップロード → ②分離(vocal/inst) → ③声に変換(Colab) → ④ミックス
   - YouTube取り込みは個人利用専用の隠しページ `#/youtube`（通常UIには出さない）

## Docker（ローカル / 本番）

compose は **ローカルと本番で分けてある**（ルート直下）。ローカルは app+フロント+DB を全部コンテナで、本番は app のみ（DB は別サーバー）。

**ローカル** — [docker-compose.local.yml](docker-compose.local.yml):
```powershell
Copy-Item docker/db/.env.example docker/db/.env    # DBパスワードを設定
docker compose --env-file docker/db/.env -f docker-compose.local.yml up -d --build
.\scripts\db.ps1 migrate                            # 初回だけテーブル作成
```
→ http://127.0.0.1:8000 （DBはホスト側 127.0.0.1:5433）

**本番** — [docker-compose.prod.yml](docker-compose.prod.yml)（DBは別ホスト）:
```
docker compose -f docker-compose.prod.yml up -d --build
# DATABASE_URL=postgresql+psycopg://voicecover:***@<db-host>:5432/voicecover を実環境変数で渡す
```

- app イメージは **フロントをビルドして同梱**（[docker/app/Dockerfile](docker/app/Dockerfile) のマルチステージ）。GPU 学習/変換は Colab 外注のため **CPU 版 torch**。
- DB の部品（初期化SQL・接続設定）は [docker/db/](docker/db/)、データ層のコードは [src/voicecover_db/](src/voicecover_db/)。DB だけ Docker で動かす手順は [docker/db/README.md](docker/db/README.md)。
- ネイティブ PostgreSQL（Docker不使用）の手順は [src/voicecover_db/README.md](src/voicecover_db/README.md)、設計意図は [docs/PLAN_marketplace.md](docs/PLAN_marketplace.md)。

> 現状アプリ本体はまだDB未使用（ファイルベース）。これはDBを使い始めるための土台。

## Colab

`notebooks/voicecover_colab.ipynb` の「②APIサーバー」セルを実行し、表示されたURLを
アプリの「設定」ページに入れる。手順は `docs/COLAB_GUIDE.md`。

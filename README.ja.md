<div align="center">

# VoiceCover Studio

**セルフホスト型の AI 歌声カバーアプリ。自分の声のモデルを学習させ、好きな曲をその声で歌わせる。
Docker で起動し、GPU の学習・変換は自分の Google Colab で動くので、手元に GPU は要りません。**

<img alt="License" src="https://img.shields.io/badge/license-MIT-blue.svg">&nbsp;
<img alt="Docker" src="https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white">&nbsp;
<img alt="Python" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">

[English](README.md)&nbsp;|&nbsp;日本語&nbsp;|&nbsp;[简体中文](README.zh.md)

<!-- デモをここに置く。docs/assets/demo.gif（15〜30秒: 分離→変換→ミックス）と
     変換前/後の音声サンプル、または UI のスクリーンショット。音声アプリでは
     これがユーザーを惹きつける最重要要素。 -->
*デモ GIF と変換前 / 後の音声サンプルをここに載せます。*

</div>

---

## 何ができるか

VoiceCover Studio は、好きな曲を自分の声で歌ったカバーに変えます。声を録音またはアップロードし、
自分の Colab GPU で RVC モデルを学習。あとは曲のボーカルを自分の声に変換し、伴奏にミックスして
戻す ── すべてローカルの Web アプリで完結します。

ホスト型の声変換サービスと違い、すべてが自分の側で動きます。アプリ・データベース・音声はあなたの
マシンに留まり、GPU 処理は第三者のサーバーではなく **あなた自身の** Colab セッションで走ります。

## 主な機能

| できること | 内容 |
| --- | --- |
| カバー作成の一気通貫 | 曲をボーカル／伴奏に分離し、ボーカルを変換し、伴奏にミックス |
| 自分の声のモデル | ブラウザ録音またはアップロード。自動でクリーン化して学習データセットに |
| ローカル GPU 不要 | 学習と声変換は自分の Google Colab 上で HTTP 経由で実行 |
| 完全セルフホスト | アプリ・DB・ファイルはローカルに留まり、第三者に送信されない |
| バックグラウンドのジョブキュー | 処理はワーカーで実行。ブラウザを閉じても続く |
| 起動はコマンド1つ | Docker Compose が app・worker・DB をまとめて起動 |

## 仕組み

```
ブラウザ (React)              あなたのマシン                      Google Colab (自分の)
     |                            |                                     |
     |  ジョブ投入 (HTTP)         |                                     |
     +--------------------------> [ FastAPI app ]                       |
                                  |   |                                 |
                                  |   +--> [ PostgreSQL ジョブキュー ]  |
                                  |            ^  SKIP LOCKED           |
      ローカルCPU:                |            |                        |
      分離 / クリーン化 / ミックス <-- [ Worker ] --+-- 学習 / 変換 ---+--> GPU
                                       |  (HTTP)
                                       +--> 結果を ./data に保存
```

app はジョブを投入し UI を配信します。ワーカーが PostgreSQL からジョブを取り出して実行します ──
分離・クリーン化・ミックスはローカル CPU、学習と声変換は自分の Colab GPU。ジョブの状態は DB に、
ファイルは `./data` に置かれます。

## クイックスタート

必要環境: Docker と Docker Compose、Colab 用の Google アカウント。

1. リポジトリを clone し、DB パスワードを設定:

   ```bash
   git clone <your-fork-url> voicecover && cd voicecover
   cp docker/db/.env.example docker/db/.env      # POSTGRES_PASSWORD を編集
   ```

2. スタック（app・worker・DB）を起動:

   ```bash
   docker compose --env-file docker/db/.env -f docker-compose.local.yml up -d --build
   ```

3. テーブルを作成（初回のみ）:

   ```bash
   docker compose --env-file docker/db/.env -f docker-compose.local.yml \
     exec app sh -c "cd src/voicecover_db && alembic upgrade head"
   ```

**http://127.0.0.1:8000** を開きます。8000 が使用中なら `docker/db/.env` の `APP_PORT` を変更してください。

## Colab GPU につなぐ

学習と変換には GPU が必要で、これは自分の Colab セッションで用意します。

1. [`notebooks/voicecover_colab.ipynb`](notebooks/voicecover_colab.ipynb) を Google Colab で開き、
   GPU ランタイムを選択。
2. セットアップセル → **API サーバー**セルの順に実行。公開 URL が表示されます。
3. アプリの **設定**ページを開き、その URL を貼り付けて保存。

これで学習・変換ジョブが自分のセッションに送られます。

## 使い方

1. **声データを追加。** お手本つきで録音、またはアップロード。解析・クリーン化されて 1 話者分の
   データセットになります。
2. **学習。** 声を選んで学習を開始。データセットが自分の Colab へ送られ、完成モデルが取り込まれます。
3. **カバーを作る。** 曲をアップロード → 分離 → ボーカルを自分の声に変換 → ミックスしてダウンロード。
   変換は曲ごとに調整可（pitch / index rate / protect / volume envelope）。

## 設定

| 項目 | 場所 | 既定 |
| --- | --- | --- |
| アプリのポート | `docker/db/.env` の `APP_PORT` | `8000` |
| DB パスワード | `docker/db/.env` の `POSTGRES_PASSWORD` | 必須 |
| DB ホストポート | `docker/db/.env` の `POSTGRES_PORT` | `5432` |
| データ置き場 | `VOICECOVER_DATA` | `./data` |

Docker を使わない場合は、ワーカーを自分で起動します:

```bash
python -m voicecover.worker            # 常駐
python -m voicecover.worker --once     # キューを空にして終了（cron / タスクスケジューラ）
```

## 安全性と適用範囲

> VoiceCover Studio は単一ユーザー・ローカル用のツールです。認証はなく CORS も全開放です。
> localhost または信頼できるネットワークで動かし、インターネットに直接公開しないでください ──
> 到達できる人は誰でも操作でき、ファイルも読めてしまいます。Colab の URL とキーは `./data` 配下に
> 平文で保存されます。

マルチユーザー／ホスト型「声マーケット」は将来の方向性で、[docs/PLAN_marketplace.md](docs/PLAN_marketplace.md)
に記述しています。まだ未実装です。

## 現状とロードマップ

現在動くもの: ローカル Docker スタック、DB 永続のジョブキューとワーカー、学習／変換／分離の一連、
冪等なジョブ投入、中断ジョブの回収。

計画中:

- 複数ワーカーの安全性、ジョブのキャンセル
- ストレージ抽象（ローカルファイル → オブジェクトストレージ）
- ホスト型マーケット向けの認証・マルチテナント

## コントリビュート

歓迎します。最初の一歩に向くもの: ドキュメント、デモ GIF、ジョブのキャンセル、ストレージ抽象。
開発環境は `./scripts/db.ps1 up` で DB を起動し、バックエンドとフロントをローカルで動かします
（[docs/](docs/) 参照）。大きな変更はまず issue で相談してください。

## 責任ある利用

権利を持つ声だけを学習し、ライセンスを持つ曲だけを変換してください。出力は AI 生成です ──
共有時はその旨を明示してください。本ソフトの利用に関する責任は利用者にあります。

## ライセンス

MIT（提案）。リリース時に `LICENSE` を追加予定。

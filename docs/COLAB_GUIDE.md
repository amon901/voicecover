# Applio_NoUI 手順書 — 自分の声で歌をカバー

Colabで詰まったときに見返す用。**ローカルのファイル変更は不要**。
声の準備・分離・ミックスは **VoiceCover Studio（GUIアプリ）** で、GPUが要る**学習・声変換だけ Colab** で行います。

ノートブック（毎回これを開く）:
**https://colab.research.google.com/github/iahispano/applio/blob/master/assets/Applio_NoUI.ipynb**

> ⚠️ ColabでWeb UI(GUI)を起動するのは規約違反。このNoUI版（セルを実行するだけ）を使うこと。

## 前提（今の環境）
- **Colab Pro（有料版）**＝ L4/A100 の速いGPU・長時間・切断されにくい。
- 学習データは話者フォルダ式: `dataset/<話者>/*.wav`（例: `dataset/myself/` に6曲・約26.6分）。
- 学習も変換も **L4 GPU** が安定＆十分速い（L4 = 3 CU/時。月100 CUで学習数回＋カバー数十曲は余裕）。

---

## 最初からやり直す（クリーンスタート）
1. 上のURLでノートブックを開く（GitHubの警告が出たら **Run anyway**）
2. メニュー **ランタイム → ランタイムのタイプを変更 → L4 GPU** → 保存（Proの特典。無ければT4でも可）
3. （前回のゴミを消すなら）**ランタイム → セッションを再起動して全てを削除**
4. **目次に頼らず、本文を上から下にスクロール**しながら、コードセル（▶ボタン付き）を順に実行

### ノートブックの実際のセル構成（確認済み）
```
Applio NoUI               （説明文。実行不要）
Install Applio
  ├ Mount Google Drive        ← ①実行
  └ Setup runtime environment ← ②実行（Mountの真下。折りたたまれてると目次から消える）
Infer
  ├ Sync with Google Drive    ← ③実行（途中保存）
  ├ Download model
  ├ Run Inference             ← 手順B（声変換）でここを使う
  └ Enable post-processing
Train
  ├ Setup model parameters    ← 手順A 学習はここから下を順に
  ├ Preprocess Dataset
  ├ Extract Features
  ├ Generate index file
  ├ Start Training
  ├ Download Pretraineds
  └ Export model
```

### 「Setup runtime environment」が見つからないとき
- **Mount Google Drive セルのすぐ下**。折りたたまれた灰色の帯（左に `>`）があれば展開。
- それでもダメなら、左上 **「Commands」🔍 → `setup` で検索**、または **Ctrl+F → `Setup runtime`**。

---

## 手順A：学習（自分や友達の声モデルを作る）

> 話者ごとに1モデル。以下の `<話者>` は GUIアプリの話者名（例: `myself`、友達なら `friend` 等）に置き換える。

### A-0. データをDriveに置く
1. GUIアプリ（声データページ）で話者の音声を整える（クリーン化）。
2. `dataset/<話者>/` の wav を、Google Drive（amonidei1118@gmail.com）の **マイドライブ直下** `<話者>_dataset` フォルダにアップ。
   - 例: `マイドライブ/myself_dataset/song02.wav … song07.wav`（6曲）
   - ※ フォルダ名・ファイル名は**半角英数のみ**。

### A-1〜A-3（共通セットアップ）
| セル | 操作 |
|---|---|
| Mount Google Drive | ▶ → 同意画面で「すべて選択」→続行（`Mounted at /content/drive`） |
| Setup runtime environment | ▶ → インストール（5〜10分） |
| Sync with Google Drive | ▶ → 途中保存をDriveに（切断時の再開用） |

### A-4. Setup model parameters
| 項目 | 値 |
|---|---|
| `model_name` | `<話者>`（例: `myself`） |
| `sample_rate` | `40k` |

### A-5. Preprocess Dataset
| 項目 | 値 |
|---|---|
| `dataset_path` | `/content/drive/MyDrive/<話者>_dataset`（デフォルトの `Darwin_Dataset` を必ず書き換え） |
| その他 | デフォルトのまま |

### A-6. Extract Features
| 項目 | 値 |
|---|---|
| `f0_method` | `rmvpe` |
| `embedder_model` | `contentvec`（推論時も同じにする） |

### A-7. Generate index file
| 項目 | 値 |
|---|---|
| `index_algorithm` | `Auto` |

### A-8. Start Training（本番 / L4・6曲向け）
| 項目 | 値 | メモ |
|---|---|---|
| `total_epoch` | `300〜400` | データ約26.6分なら過学習しにくい。質UP |
| `batch_size` | `12〜16` | **L4(24GB)向け**。OOMなら下げる（T4は8） |
| `pretrained` | `True` | 必須 |
| `save_every_epoch` | `25` | 途中保存 |
| `tensorboard` | `True` | 損失を確認 |
| `overtraining_detector` | `False` | 試聴で止め時を判断 |

▶ 実行 → 学習開始。L4なら **30〜50分目安**。Proは切れにくいが、念のためタブは開いたままで。

### A-9. Export model
| 項目 | 値 |
|---|---|
| `export_for` | `inference` |
▶ → `マイドライブ/ApplioExported/<話者>.zip` に出力。

---

## 手順B：声変換（カバーしたい曲ごと）

### B-0. 原曲ボーカルをDriveにアップ
GUIアプリ（カバー作成）で曲を分離 → `cover_work/<曲名>/vocal.wav` を Drive のマイドライブ直下にアップ
（→ `マイドライブ/vocal.wav`。複数曲なら `vocal_曲名.wav` 等に分ける）。

### B-1. Run Inference
| 項目 | 値 | メモ |
|---|---|---|
| `model_name` | `<話者>` | 学習した話者名 |
| `input_path` | `/content/drive/MyDrive/vocal.wav` | B-0でアップしたボーカル |
| `export_format` | `WAV` | |
| `f0_method` | `rmvpe` | |
| `f0_up_key`（ピッチ） | **`0`**=男性→男性曲 / **`+12`**=男性→女性曲 | 曲に合わせる |
| `rms_mix_rate` | `0.2` | |
| `protect` | `0.33` | サ行が荒れたら 0.2 |
| `index_rate` | `0.7` | 声が薄ければ上げる |
| `embedder_model` | `contentvec` | 学習(A-6)と必ず同じ |
▶ → `/content/output.wav` に出力。

### B-2. 結果をアプリに取り込む
`/content/output.wav` をダウンロード → GUIアプリ「カバー作成」③の **「変換後の声を取り込む」** で投入
（または `converted_vocal.wav` にリネームして `cover_work/<曲名>/` に置く）。

### B-3. ミックス
GUIアプリ「カバー作成」④で **ミックス** → `cover_out/<曲名>_cover.wav` が完成。
（声が小さい/大きいときはボーカル音量スライダーで調整）

---

## 効率よく使う（Colab Pro / L4）
- **使わない時はランタイムを切断**（GPU確保中はCUを消費。放置が一番もったいない）。
- 学習は L4（速い）、変換は軽いので L4 でも T4 でもわずか。節約したいなら変換だけ T4。
- 複数曲は **1セッションでまとめて変換**（インストール1回で済む）。
- L4=3CU/時。月100CUで「学習数回＋カバー数十曲」は余裕。足りなければ $9.99/100CU 追加 or Pro+（500CU＋バックグラウンド実行）。

## 付録：曲を手動でダウンロードする（yt-dlp コマンド）

GUIアプリ「カバー作成」①でもダウンロードできるが、自分でコマンドを打って取り込みたいとき用。

**実行場所**: PowerShell を開き、プロジェクトのルート `C:\Users\ideia\Desktop\myproject\sbv2-test` で実行（パスが相対指定のため）。

**テンプレート**（`保存名` と URL を書き換えて使う）:
```powershell
yt-dlp -x --audio-format wav --ffmpeg-location "C:\Users\ideia\Desktop\myproject\sbv2-test\venv\Lib\site-packages\imageio_ffmpeg\binaries" --no-playlist -o "voice_cover\cover_src\保存名.%(ext)s" "ここにURL"
```

**実例**（song2 として取り込む）:
```powershell
yt-dlp -x --audio-format wav --ffmpeg-location "C:\Users\ideia\Desktop\myproject\sbv2-test\venv\Lib\site-packages\imageio_ffmpeg\binaries" --no-playlist -o "voice_cover\cover_src\song2.%(ext)s" "https://www.youtube.com/watch?v=gmLXEmCExIE"
```

**メモ**
- `-x --audio-format wav` … 音声だけ取り出して wav に変換。
- `--ffmpeg-location` … 同梱の ffmpeg を指定（PATHに無くても変換できる）。
- `--no-playlist` … プレイリスト/ラジオURLでも1曲だけ取得。
- 出力先 `voice_cover\cover_src\` … ここに置けば、GUIアプリの②分離にそのまま出てくる。
- `保存名` は**半角英数のみ**（日本語・スペースは後の処理でエラーの元）。
- `yt-dlp` が見つからない場合は、フルパス `C:\Users\ideia\AppData\Local\Programs\Python\Python312\Scripts\yt-dlp.exe` で呼ぶ。

---

## つまずき対処
| 症状 | 対処 |
|---|---|
| Setup runtime environment が無い | Mount の真下。折りたたみ展開 or Commands🔍で `setup` 検索 |
| mount failed | 同意画面で「すべて選択」していない。再実行→全チェック→続行 |
| preprocess でデータが空 | `dataset_path` の書き換え忘れ／別アカウントのDriveに置いた |
| FFmpeg/UTF-8 エラー | フォルダ/ファイル名に日本語・スペース。半角英数のみに |
| GPUに繋がらない/CPUになる | ランタイムのタイプが GPU(L4/T4)か確認。Proなら割り当てが安定 |
| 学習中にOOM | `batch_size` を 16→12→8→6 と下げる |
| ランタイム切断 | A-3済みなら再開可。A-1→A-2→A-3を再実行→A-4で同じ `model_name`/`sample_rate`→A-8再実行 |

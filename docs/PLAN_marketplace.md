I have the full execution plan and the detailed review. I'll produce the revised execution plan incorporating all critical and important findings. This is a writing/synthesis task — the plan document goes directly in my response.

# VoiceCover Studio — クラウド・マーケット化 実行計画書（改訂版 v2）

> **エグゼクティブサマリ**: 本書は、ローカル単一ユーザー版の AI 歌声カバーアプリを「日本市場向け・声マーケット型・広告収益還元」の公開 SaaS へ移行するための統合実行計画の改訂版である。初版に対する辛口レビューの致命・重要指摘をすべて取り込み、(1) MVP の GPU は **運営 Colab 流用を撤回し最初からマネージドGPU/実GPU**（`colab.py` は HTTP プロトコルのみ流用）、(2) 同意録音の循環脆弱性に対し **収益受領者 eKYC 前倒し＋公開前モデレーション必須**、(3) 資金決済法回避の建て付けを **v1 台帳実装前のゲート条件**に格上げ、(4) 按分台帳を **確定広告収益→声別Score按分の中間スナップショットを持つ三段構造＋`is_valid`再評価窓**で監査可能に、(5) **MVP を「招待制・運営審査公開・最小計測」に再縮約**し同意録音/声紋/通報を v1 ゲートへ後ろ倒し、を反映した。コスト見積りは点推定から **感度表（楽観/中央/悲観）**へ、MVP の分離は **CPU 据え置き**へと改めた。本書は技術・事業の設計指針であり法的助言ではない。**[要専門家確認]** を付した箇所は、日本の弁護士・税理士のレビューなしに実装・公開してはならない。

---

## 0. 改訂サマリ（初版からの主要変更）

| # | 区分 | 初版 | 改訂版 | 根拠（レビュー指摘） |
|---|---|---|---|---|
| 1 | GPU(MVP) | 運営 Colab 流用に直列キュー | **マネージドGPU(Modal)または運営実GPU(常時起動VM)**。`colab.py` は zip→job→poll→DL プロトコルのみ流用、Colab 実体は不使用 | F-致命: 自計画の「Colab即廃止」と矛盾、運営でも商用ToS違反/BAN |
| 2 | 分離(MVP) | GPU 化前提 | **CPU 据え置き（既存 `separate_cover`/Demucs）**。GPU 化は声変換のみ | A-重要: 分離は安価、CPU継続が MVP 最小コスト |
| 3 | 本人性担保 | 同意録音＋声紋照合で `published` | **収益受領者 eKYC 前倒し＋公開前モデレーション必須＋ライブネス**。同意録音だけで自動公開しない | C-致命: サービス自身が偽装同意の生成器になる循環脆弱性 |
| 4 | 公開 | セルフ公開 UI | **MVP は運営手動キュレーション公開（セルフ公開 UI を作らない）** | C-重要/E-重要: 著名人声の事後削除は手遅れ |
| 5 | 資金決済法 | [要専門家確認]のまま土台 | **法的結論を PAY-1 前のゲート条件に明記**。未確認なら台帳 DDL を実装しない | B-致命 |
| 6 | 按分台帳 | revenue_events→ledger | **revenue_events→allocations(比率スナップショット)→ledger の三段＋入力Score保存＋冪等キー** | D-重要: 日次プール→声別按分が再現不能 |
| 7 | is_valid | 記録時 bool 固定 | **可変（再評価可）＋月次締め前の再判定バッチ＋リザーブ/クローバック** | G-重要: 事後ボット判明分を遡及無効化できない |
| 8 | 原盤権 | rights_attested チェックのみ | **音声フィンガープリント照合による流入ブロック(v1必須)＋公開ゲート二層化（公開は権利クリアのみ／私的変換は非公開固定）** | B-致命 |
| 9 | コスト | 点推定（変換$238等） | **「件数×実測GPU秒×単価＋常駐×単価＋pull転送」式に分解した感度表**。為替±15%バッファ | A-重要 |
| 10 | MVP規模 | 55〜70pt | **招待制・運営審査で再縮約。法務系は実装ptと外部レビュー期間(カレンダー)を分離計上** | E-重要 |
| 11 | 削除/撤回 | rmtree不十分の認識のみ | **同意撤回時のカスケード方針（派生物の非公開化/削除・既支払原資の扱い）を明文化** | B-重要 |
| 12 | 透かし/来歴 | v1送り | **「AI生成」明示＋出力メタへの生成元記録は MVP（`core.mix`出力直後）** | C-軽微 |

---

## 1. エグゼクティブサマリ（事業と移行の骨子）

### 何を作るか
「**任意ユーザーが自分の声モデルを公開し、他ユーザーがその声で曲のボーカルを変換してカバーを作る**」マーケット型 Web サービス。広告で収益化し、収益を「声の提供者」へ印税的に還元する。日本市場・MVP からの段階構築。

### 現状（ローカル版）からの差分
現状は **DB なし・認証なし・単一ユーザー・「ファイル存在＝状態」**。React SPA を FastAPI が静的配信し、重い処理（分離/クリーン化/ミックス）はローカル CPU、GPU 推論（学習/声変換）は各ユーザーの Colab+ngrok に HTTP プロキシ。識別子は人間が付けたフォルダ名＝主キー。

移行の骨子は **5 本**:

1. **状態を Postgres に移す** —「ファイル存在＝状態」を全廃。DB を真実の源に。識別子は名前 → UUID。
2. **音声実体をオブジェクトストレージ + CDN へ** — Cloudflare R2 + 署名URL。`/api/audio?path=` のプロセス経由配信を廃止。
3. **認可・テナント分離を新設** — 認証 + 所有権チェック + Postgres RLS の三層。
4. **ジョブを永続キュー + GPU ワーカーへ** — in-memory `jobs.py` を廃し、DB永続ジョブ → Arq + Redis。**Colab+ngrok を捨て、MVP から マネージド/実 GPU**（プロトコルのみ流用）。
5. **マーケット/収益/コンプラ層を新規構築** — 公開声の検索・利用、再生計測、広告収益→提供者按分、同意・権利・通報・削除。

### 再利用 vs 作り直し
- **再利用**: `core.py` の処理ロジック（分離 `separate_cover`、クリーン化 `import_voice`/`_to_clean_mono`、ミックス `mix`、解析 `analyze`）と `colab.py` の「zip→ジョブ→ポーリング→結果DL」**HTTP プロトコル（Colab 実体は捨てる）**。フロントの画面構成と `lib/api.ts`。
- **作り直し**: `jobs.py`（揮発ジョブ）、`main.py` のルーティングと「ファイル存在＝状態」前提、名前ベース識別子、`CORS *`、`_config.json` 平文、認証/認可/マーケット/収益/コンプラ層。

### MVP の合否ライン
**招待制クローズドβ**で「**運営が審査・公開した声で、招待ユーザーが自分のカバーを作れ、その声が何回使われ・再生されたかが DB に記録される**」価値ループが 1 周回ること。**金銭支払いは MVP では行わず、還元の原資データ（誰の声が何回使われたか）を貯めるだけ**。

---

## 2. 全体アーキテクチャ

### 構成図

```
[ブラウザ: React SPA(現資産流用)+広告枠1種]
        │ HTTPS
[CDN: Cloudflare Pages]  ← SPA静的配信 / 音声は署名URLでCDN直配信(v1)、MVPは単一バケット
        │
[API層: FastAPI ステートレス]
  認証(JWT検証) / 認可(所有権) / マーケットAPI / 署名URL発行 / 計測受信
        │            │              │                │
   [PostgreSQL]   [Redis(v1)]   [Object Storage]   [eKYC/IDaaS]
   全メタ/権利/   queue+        R2 +CDN            本人確認(収益受領者)
   収益/監査/job  pub/sub                          
        │ consume(レーン別)
[ワーカー層 — 全てマネージド/実GPU。Colab実体なし]
  ┌ 分離ワーカー  : MVP=CPU据え置き → v1=L4/L40S      ┐
  ┌ 推論ワーカー  : マネージドGPU(L40S) ウォームmin=1   ├ 進捗 Redis pub/sub→API→SSE(v1)
  └ 学習ワーカー  : マネージドGPU(A100) 低優先/スポット ┘  MVPは単一GPU直列+ポーリング
[横断: Sentry / Prometheus+Grafana / 構造化ログ / audit_log(ロール分離・改ざん耐性)]
```

### 確定した設計判断

| 論点 | 確定 | 理由 |
|---|---|---|
| デプロイ単位 | **API と ワーカーの 2 単位**（同一イメージ、起動コマンドで切替） | スケール単位だけ分ける |
| ジョブ基盤 | **MVP=DB永続ジョブ＋単一ワーカー直列** → **v1=Arq + Redis + 複数ワーカー** | 段階統合 |
| **GPU(MVP)** | **マネージドGPU(Modal)または運営実GPU(常時起動GPU付きVM)**。`colab.py` は HTTP プロトコルのみ流用、**Colab 実体は MVP から不使用** | **Colab は運営アカウントでも商用ToS違反/BANリスク。自計画のColab廃止方針と整合させる** |
| **分離(MVP)** | **CPU 据え置き（既存 `separate_cover`）**。GPU 化は声変換レーンのみ先行 | 分離は安価、CPU継続が最小コスト |
| GPU(v1/v2) | v1=Modal一本（または日本要件強ければさくら高火力）。v2=専有+サーバーレスのハイブリッド（月稼働≈25%超で専有が安い分岐） | 段階最適化 |
| ストレージ | **R2 推奨**（egress 無料）。MVP 単一バケット、v1 で CDN+署名URL本格化 | 全設計一致 |
| ルーティング | **react-router(BrowserRouter)**。共有/OGP のため。公開ページ SSG は v2 | — |
| 進捗通知 | **MVP=ポーリング(`useJob()`無改修)** → **v1=SSE主軸** | 妥当な割り切り |
| 識別子 | **全リソース UUID 参照**。名前＝主キー全廃 → パストラバーサル根絶 | — |
| yt-dlp 原曲DL | **公開版から除外**（`POST /api/cover/download` を無効化/開発限定）。入口はユーザーアップロードのみ | 最大の著作権防衛線 |
| **公開モデル** | **MVP=運営手動キュレーション公開（セルフ公開 UI なし）** → v1=公開前モデレーション付きセルフ公開 | 著名人声の事後削除は手遅れ |

---

## 3. PostgreSQL データベース設計

### 共通規約
- **PK は `uuid`（`gen_random_uuid()`）**。例外: 純追記の大量ログ（`ad_impressions`, `audit_log`, `play_events`）は `bigint identity`。
- **時刻は `timestamptz`（UTC）**。可変テーブルに `updated_at`（共通トリガ）。
- **状態は `text + CHECK`**（ENUM は使わない、マイグレーション安全性優先）。
- **金額は二層**: 微小・按分は `numeric(20,6)`（マイクロ円）、確定残高/送金は `bigint`（円）。**float は使わない**。台帳は append-only、訂正は逆仕訳。**マイクロ→円の確定丸めは「切り捨て・残差はプール繰越」を台帳ルールに固定**（D-軽微対応）。
- **ソフトデリート**は主要エンティティのみ（`deleted_at`）。台帳・ログは不変。生存行一意は部分ユニークインデックス。
- **RLS** を最後の砦に。API は各 Tx 先頭で `SET LOCAL app.user_id`。
- **改ざん耐性（D-軽微対応）**: `audit_log` / 台帳系は **アプリ用 DB ロールに UPDATE/DELETE 権を付与しない**。`audit_log` は前行ハッシュを含む簡易ハッシュチェーン（`prev_hash`,`row_hash`）。

### 初期マイグレーション（拡張・トリガ）

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS citext;      -- email/handle 大小無視

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;
```

### MVP コアテーブル（DDL 抜粋・改訂点を反映）

**users** — eKYC とモデレーション権限を MVP から保持（C-致命対応）

```sql
CREATE TABLE users (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  external_id       text,
  email             citext NOT NULL,
  email_verified_at timestamptz,
  password_hash     text,                            -- argon2id
  handle            citext NOT NULL,
  display_name      text   NOT NULL DEFAULT '',
  avatar_url        text,
  status            text   NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','suspended','banned','deleted')),
  role              text   NOT NULL DEFAULT 'user'
                    CHECK (role IN ('user','provider','moderator','admin')),
  is_invited        boolean NOT NULL DEFAULT false,   -- MVP=招待制ゲート
  kyc_status        text   NOT NULL DEFAULT 'none'
                    CHECK (kyc_status IN ('none','pending','verified','rejected')),
  birthdate         date,
  age_verified_at   timestamptz,
  country           char(2) NOT NULL DEFAULT 'JP',
  invoice_number    text,                            -- 適格請求書 T+13桁（v1）
  tax_form_status   text   NOT NULL DEFAULT 'none'
                    CHECK (tax_form_status IN ('none','submitted','verified')),
  locale            text   NOT NULL DEFAULT 'ja-JP',
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  deleted_at        timestamptz
);
CREATE UNIQUE INDEX uq_users_email  ON users (email)  WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX uq_users_handle ON users (handle) WHERE deleted_at IS NULL;
CREATE TRIGGER trg_users_updated BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

**voice_models** — `moderation_status` の遷移を「**公開前承認制**」として運用（C-重要対応）。`status='published'` への遷移は `moderation_status='approved'` を**前提条件**とする（アプリ層＋将来トリガで強制）。

```sql
CREATE TABLE voice_models (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  provider_user_id  uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  name              text NOT NULL,
  slug              citext NOT NULL,
  description       text NOT NULL DEFAULT '',
  tags              text[] NOT NULL DEFAULT '{}',
  language          text NOT NULL DEFAULT 'ja',
  engine            text NOT NULL DEFAULT 'rvc' CHECK (engine IN ('rvc','sbv2')),
  sample_rate       int  NOT NULL DEFAULT 40000
                    CHECK (sample_rate IN (16000,32000,40000,44100,48000)),
  has_index         boolean NOT NULL DEFAULT false,
  pth_object_key    text,
  index_object_key  text,
  visibility        text NOT NULL DEFAULT 'private'
                    CHECK (visibility IN ('private','unlisted','public')),
  status            text NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft','training','ready','published',
                                      'rejected','disabled','deleted')),
  moderation_status text NOT NULL DEFAULT 'pending'   -- ★MVP:公開前承認必須
                    CHECK (moderation_status IN ('pending','approved','flagged','removed')),
  revenue_share_bp  int NOT NULL DEFAULT 5000
                    CHECK (revenue_share_bp BETWEEN 0 AND 10000),
  use_count         bigint NOT NULL DEFAULT 0,
  play_count        bigint NOT NULL DEFAULT 0,
  published_at      timestamptz,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  deleted_at        timestamptz
);
CREATE UNIQUE INDEX uq_vm_provider_slug ON voice_models (provider_user_id, slug)
  WHERE deleted_at IS NULL;
CREATE INDEX ix_vm_public ON voice_models (visibility, status, published_at DESC)
  WHERE deleted_at IS NULL AND visibility='public' AND status='published';
CREATE INDEX ix_vm_tags ON voice_models USING gin (tags);
CREATE TRIGGER trg_vm_updated BEFORE UPDATE ON voice_models
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

**voice_consents** — 本人同意。**声紋保存（`fingerprint_vector`）は法的結論が出るまで実装しない（B-重要対応）**。MVP では列を作らず、v1 で「保持可否・保持期間・越境」の結論後に追加マイグレーションで導入する。

```sql
CREATE TABLE voice_consents (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  voice_model_id    uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  user_id           uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  consent_type      text NOT NULL
                    CHECK (consent_type IN ('self_voice','third_party_rights','synthetic')),
  is_own_voice      boolean NOT NULL,
  status            text NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','revoked','expired','superseded')),
  consent_text_version text NOT NULL,
  consent_phrase    text,                            -- サーバ動的生成フレーズ
  consent_audio_key text,
  -- fingerprint_vector は法的結論後に v1 で追加（MVPでは保存しない）
  liveness_passed   boolean,                         -- v1: ライブネス検出結果
  agreed_at         timestamptz NOT NULL,
  agreed_ip         inet,
  evidence          jsonb NOT NULL DEFAULT '{}',
  revoked_at        timestamptz,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_vc_active ON voice_consents (voice_model_id) WHERE status='active';
CREATE TRIGGER trg_vc_updated BEFORE UPDATE ON voice_consents
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

**datasets / dataset_files**, **source_tracks**, **cover_jobs / cover_outputs**, **jobs** は初版 DDL を踏襲（③準拠）。改訂点のみ明示:

- **source_tracks（B-致命対応）**: `is_publishable` の運用ロジックを定義する。`fingerprint` 列（音声指紋）と `fp_match_status`（`none|clear|matched_blocked`）を追加し、**既知原盤一致は流入時ブロック（v1必須）**。公開ゲート二層化: **`visibility='public'` は `rights_status IN ('owned','licensed','public_domain')` かつ `fp_match_status='clear'` の時のみ許可。それ以外は `visibility='private'` 固定（私的変換のみ）**。

```sql
ALTER TABLE source_tracks
  ADD COLUMN fingerprint     bytea,
  ADD COLUMN fp_match_status text NOT NULL DEFAULT 'none'
    CHECK (fp_match_status IN ('none','clear','matched_blocked'));
-- 公開ゲート（アプリ層で強制、v1でトリガ化）:
--   visibility='public' を許すのは
--     rights_status IN ('owned','licensed','public_domain')
--     AND fp_match_status='clear' AND rights_attested=true
```

- **cover_outputs（D-重要対応）**: 「AI 生成」明示と生成元記録を MVP から保持（C-軽微対応）。`provenance jsonb`（生成元モデル・ソース・透かしID）を追加。`voice_model_id` は**還元の起点・不変**であることをコメントで固定。

```sql
ALTER TABLE cover_outputs
  ADD COLUMN provenance jsonb NOT NULL DEFAULT '{}',  -- C2PA相当:生成元モデル/ソース/watermark_id
  ADD COLUMN is_ai_generated boolean NOT NULL DEFAULT true;
```

- **jobs**: in-memory `jobs.py` の永続化（`{status,message,result,error}` 互換、`FOR UPDATE SKIP LOCKED` 取り出し）。初版 DDL のまま。

**play_events** — 再生計測。**`is_valid` を可変（再評価可）にし、検証世代を持つ（G-重要対応）**。

```sql
CREATE TABLE play_events (
  id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cover_output_id uuid NOT NULL REFERENCES cover_outputs(id) ON DELETE RESTRICT,
  -- 非正規化: cover_outputs が正・本列は生成時コピーで不変（D-重要対応コメント）
  voice_model_id  uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  listener_user_id uuid REFERENCES users(id),
  is_valid        boolean NOT NULL DEFAULT true,      -- ★可変。事後再評価で更新
  valid_eval_at   timestamptz,                        -- 最終再評価時刻
  valid_eval_gen  int NOT NULL DEFAULT 0,             -- 再評価世代（締め前バッチで+1）
  ms_played       int,
  client_signals  jsonb NOT NULL DEFAULT '{}',        -- 可視性/指紋/IP由来の異常スコア入力
  occurred_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_pe_voice ON play_events (voice_model_id, occurred_at);
CREATE INDEX ix_pe_revalidate ON play_events (valid_eval_gen, occurred_at);
```

### 同意撤回時のカスケード方針（B-重要対応・新設）
`voice_models` と `cover_outputs` は `ON DELETE RESTRICT`（実体の参照整合を守る）。物理削除ではなく**状態遷移で撤回を表現**する。提供者が声を削除/同意撤回した場合の確定方針:

1. `voice_consents.status='revoked'` を記録（証跡 `revoked_at`）。
2. 当該 `voice_model.status='disabled'`, `visibility='private'` に遷移 → **新規カバー生成を停止**。
3. **既存の派生 `cover_outputs` は `visibility` を強制的に `private` に落とし `moderation_status='removed'`（＝公開停止・配信停止）**。R2 実体は保持しつつ CDN は失効（署名URL再発行を停止）。
4. **物理削除要求（個人情報削除権）**は別バッチで R2 実体・CDN キャッシュ・（v1で導入する）声紋・関連 `play_events` の `is_valid=false` 化まで到達させる。
5. **既支払い原資の扱い**: 撤回時点までに確定済みの按分原資は**遡及取消しない**（台帳は不変・逆仕訳しない）。撤回後の再生は原資化しない。この方針を提供者規約に明記。**[要専門家確認]**

### 収益台帳（v1で導入・三段構造に改訂、D-重要対応）
按分の監査可能性を担保するため、**確定広告収益（面/日次粒度）→ 声別按分比率の計算スナップショット → 台帳**の三段を明示する。各段に**冪等キー**と**再計算可能な入力スナップショット**を持たせる。

```
ad_impressions(生ログ・bigint)
   ↓ 広告API確定収益を日次取得
revenue_events(面/日次, gross_micro, net_micro, idempotency_key, source='ad_api')
   ↓ プール→声別比率の計算（入力Score内訳を必ず保存）
allocations(★新設: revenue_event_id, period, pool_type('direct'|'common'),
            voice_model_id, score_input jsonb, share_ratio numeric(10,9),
            amount_micro, calc_gen int, idempotency_key)
   ↓
royalty_ledger(allocation_id, beneficiary_user_id, role, share_bp,
               amount_micro, idempotency_key)   -- append-only
   ↓ マイクロ→円 切り捨て・残差プール繰越
wallet_entries(amount bigint, balance_after)
   ↓
payouts(amount, tax_withheld, net_amount, status)
```

**新設 `allocations` の要点**: その期の声別 `Score` 内訳（Plays/Generates/RewardViews の valid 集計）を `score_input jsonb` に**丸ごと保存**する。これにより「いつでも再計算・監査可能」を**実際に**満たす（初版は入力未保存で再現不能だった）。`calc_gen` は `play_events.valid_eval_gen` と対応づけ、再評価後の再按分を世代管理する。

**按分の有効率の一意定義（D-重要対応）**: 広告収益は**カバー再生時に発生**するため、**按分は「再生イベント発生時点で有効な `revenue_share_bp`」を採用する**。採用ソースは `cover_jobs.revenue_share_bp`（生成時スナップショット）ではなく、**再生時点の率**とし、`allocations.score_input` にその率を記録する。三箇所（`voice_models`/`cover_jobs`/`royalty_ledger`）の役割を「現行率／生成時参考値／記帳時確定値」と明文化し、**台帳の確定値は `royalty_ledger.share_bp` が唯一の真実**とする。

### マイグレーション方針（Alembic）
- SQLAlchemy 2.0（async, asyncpg）+ Alembic。**1 リビジョン=1 論理変更**、手動 DDL 禁止。
- autogenerate が取りこぼす **CHECK 制約 / 部分ユニークインデックス / 拡張 / トリガ / パーティション**は手書き。
- 本番は **expand → migrate → contract**。インデックスは `CREATE INDEX CONCURRENTLY`。`downgrade()` 必須。
- 既存ローカルデータ移行はワンショットで「初期管理ユーザー1人」に全紐付け → 後で本人へ付け替え。**`_config.json` の平文 API キーは移行せず破棄**。

---

## 4. GPU/インフラと概算コスト

### Colab を本番で使えない理由（MVP からも除外）
**ToS 違反（商用バックエンド禁止＝BANリスク。運営アカウントでも同じ）／セッション揮発（最大12h・人手再起動）／手動起動／URL不安定／単一テナント無分離／スケール不能／SLA・監視ゼロ**。`colab.py` の `_poll` が 404 を「②セルを再実行しないで」と人間に頼む実装は本番前提を満たさない。**MVP から実体は不使用**。ただし「zip→ジョブ→ポーリング→結果DL」の HTTP プロトコルは新ワーカーの I/F として流用する。**流用時は `_poll` の人間向け文言・`_uploaded` のプロセス内 `set`・同期ブロッキング・単一モデルスロット前提を新ワーカー実装で置換する（F-軽微/重要対応）**。

### ワークロード別の配置（3レーンに物理分離・MVP改訂）

| ワークロード | 実体 | MVP 配置 | v1 配置 | スケール |
|---|---|---|---|---|
| ボーカル分離 | Demucs/BS-Roformer | **CPU 据え置き（既存 `separate_cover`）** | サーバーレス L4/L40S | 安価なので GPU 化を遅らせる |
| 声変換/TTS | Applio RVC + SBV2 | **マネージドGPU(L40S) または運営実GPU。単一GPU直列** | L40S + ウォーム常駐 min=1 | 体感重視。人気モデルを温める |
| 学習 | RVC train | マネージドGPU(A100) 低優先 | A100 スポット・同時数/課金上限 | 低優先 |

**要点**: 推論と学習を別関数・別キューに物理分離。モデルは R2 に正本＋起動時 pull＋Volume キャッシュ、共通モデル（Demucs/Roformer/SBV2 base）はイメージ焼き込み。**推論レーンはコールドスタート（モデル pull 数百MB〜GB）が「変換数秒」の体感目標と両立しないため、v1 で `min=1` ウォーム常駐を前提とする（F-重要対応）。「数秒」はウォーム時のみと注記**。

### コスト感度表（A-重要対応：点推定を式分解＋楽観/中央/悲観に）
**コスト式**: `レーン月額 = 件数 × 実測GPU秒 × 単価($/GPU秒) + 常駐時間 × 単価 + pull転送($/GB×回数)`。前提を明示し変数化する。1USD=155円（**±15% バッファを明記**、A-軽微対応）。前提が月1万カバー＋月1,000学習。

| レーン | 主変数 | 楽観 | 中央 | 悲観 | 備考 |
|---|---|---|---|---|---|
| 分離(MVP=CPU) | CPU 時間 | ほぼ0(既存VM内) | ほぼ0 | ほぼ0 | **GPU化しないのが MVP 最小コスト** |
| 声変換(L40S) | 実測秒30/45/70・単価変動 | $150 | $260 | $430 | コールド比率・min=1常駐が上振れ要因 |
| 学習(A100) | epoch(既定300)・データ秒・GPU種 30/45/75分 | $900 | $1,500 | $2,800 | **最不確実。総額7〜8割。最大の削減主戦場** |
| ウォーム常駐(min=1) | 1機種24/7 | $0(MVPは常駐なし) | $250 | $500 | **件数比例と別建て。1機種24/7で数百ドル** |
| pull転送・ストレージ・CDN | モデルサイズ・回数 | $80 | $180 | $460 | scale-to-zero は毎回 pull |
| **合計レンジ** | — | **≈$1,130** | **≈$2,190(≈34万円)** | **≈$4,190(≈65万円)** | 為替±15%で更に変動 |

**読み方**:
- **学習が総コストの 7〜8 割**。削減の主戦場は **epoch・データ秒数・GPU種別・スポット利用**。RVC 学習は `total_epoch=300`（コード既定）・データ量・sample_rate で大きく変動するため、**学習は有料化/枚数制限を前提に「赤字上限」を別途算出**（A-重要対応）。
- **分離・変換は CPU/安価GPU で安い**。**MVP では分離 CPU 据え置きが最小コスト**（初版の「CPU撤廃が得」という一方的記述を撤回、A-重要対応）。
- **1カバー原価**は中央 ≈ 5.5円だが、**為替・使用率・コールドスタート比率の感度が高く「健全」と断定しない**。悲観シナリオでは倍以上。

### 環境・CI/CD・監視
- 3環境+ローカル（local は docker-compose で Postgres/Redis/MinIO 模擬）。IaC は Terraform。シークレットは Secrets Manager（`_config.json` 平文全廃）。
- CI: ruff/mypy/pytest + フロント eslint/tsc + Docker build + Trivy。CD: staging 自動→production 手動承認。ワーカーは graceful drain。
- 監視: Sentry（`traceback.print_exc()` を置換）/ Prometheus+Grafana（キュー深さ・GPU稼働率・**コールドスタート秒数を実測**）/ 構造化ログ（request_id/user_id/job_id）/ `audit_log`（ロール分離・ハッシュチェーン）。

---

## 5. 収益化と提供者還元

### お金の流れ（法的建て付け・ゲート条件化）
**広告収益はいったんプラットフォーム自身の売上として計上し、そこから提供者へ「報酬」として支払う**。これにより収納代行/為替取引（資金決済法登録）を原則回避する方向で整理する。利用者の金を預かって分配する C2C エスクロー型は採らない。

> **[ゲート条件・B-致命対応] 資金決済法・収納代行該当性の法的結論を、PAY-1（按分エンジン）着手前の必須ゲートとする。** 結論が出るまで `revenue_events/allocations/royalty_ledger/wallets/payouts` の台帳 DDL を実装しない。建て付けが崩れると収益モデル全体（台帳・Stripe Connect・源泉）が作り直しになるため、曖昧なまま台帳を実装する手戻りを回避する。**[要専門家確認]**

### 広告（MVP は1種のみ）
- MVP: 自社配信の固定枠1種（プレロール/バナー）。v1 で AdSense 連携、v2 で動画リワード SSP・直販。
- **広告を載せる面は権利クリアなコンテンツに限定**（AdSense/AdMob ポリシー違反＝アカウント停止回避）。**公開ゲート二層化（§3）により、広告は権利クリア公開カバーにのみ表示**。

### 計測（二層・サーバ側が真実）
- **広告側（収益の真実）**: 広告レポート API で確定収益を日次取得＝按分の原資。
- **自社イベント**: フロント→バックエンドへ `play_event`/`reward_complete`/`generate` を記録。**金額直結の確定値は S2S コールバックか広告 API**（クライアント JS は比率決定にのみ使用）。
- 有効再生の定義: **30% 以上 or 30 秒以上**＋可視性（Page Visibility API）。
- **直課金プールの面-声紐付けはサーバ側で広告表示要求時に確定（クライアントJSに決めさせない）し、広告APIのプレースメントIDと突合（G-重要対応）**。

### 按分ロジック（v1）
二段プール: **直課金プール**（特定の声の面の確定収益→その提供者へ直接）＋**共通プール**（非紐付け収益→寄与スコア比で按分）。

```
Direct(v)      = Σ revenue(声vの面, valid=true)
Score(v)       = w1·Plays(v) + w2·Generates(v) + w3·RewardViews(v)   (valid のみ)
CommonShare(v) = CommonPool × Score(v) / Σ_k Score(k)
Payout(v)      = (Direct(v) + CommonShare(v)) × (1 − platform_fee_rate)
```
- **プラットフォーム手数料 30%（提供者 70% 還元）**を MVP 基準。内部計算はマイクロ円整数、端数はプール繰越（切り捨て）。月次締め後は再計算しない。
- **按分入力（その期の Score 内訳）は `allocations.score_input` に保存し、再現可能にする（D-重要対応）**。

### 不正対策（valid 判定を多層・按分の奪い合いまで防御、G-重要対応）
- 入口: 自己再生除外（user_id/デバイス指紋/IP）・重複デデュープ（時間窓）・ボット検知（有効再生定義＋Turnstile＋データセンターIP除外）・リワードは S2S 署名検証のみ。
- **「確定広告収益を原資にすればボット分は原資に入らない」は半分だけ正しい**: 原資総額はボット影響を受けにくいが、**按分の分母（声別 Score）はボットで膨らませられ、共通プールの奪い合いで不正が成立する**。対策として **声別 Score に異常検知（単一声への再生集中・新規アカウント比率）＋リザーブ/クローバック**を適用。
- **`is_valid` の事後再評価窓（G-重要対応）**: `is_valid` は可変。**月次締め前に再判定バッチ（`valid_eval_gen` を進める）を台帳フローに組み込む**。締め後は不変。これにより「事後にボット判明した再生を遡及無効化」を成立させつつ「月次締め後は再計算しない」と両立。
- **死蔵残高（G-軽微対応）**: 最低支払額 ¥5,000 未達の繰越が永久滞留する提供者の**失効規定を利用規約に明記**し、会計上の負債計上を税理士確認。**[要専門家確認]**

### 支払い（v1〜）
- **Stripe Connect Express**（KYC を Stripe に委譲）＋月次 Transfer。最低支払額 **¥5,000**（未達繰越）。
- **日本の税務 [要専門家確認]**: 著作権使用料的報酬は**源泉徴収対象になり得る**（10.21%、Stripe は自動処理しないので**プラットフォームが天引き・納付**）。インボイス（T番号）有無で仕入税額控除を分岐。年間支払一定額超で支払調書提出。**国外提供者・多通貨は MVP/v1 では対象外**（クロスボーダー資金決済法回避）。

### MVP で「作る/後回し」
- **作る**: 広告1種、サーバ側 `play_events` 記録（声紐付け・`is_valid` 可変設計）、最小の自己再生除外、提供者ダッシュボード（使用回数・再生数の**表示のみ**）。
- **後回し（v1/v2）**: 按分計算エンジン（三段台帳）、Stripe 送金、源泉/インボイス、動画リワード、リアルタイム按分。

---

## 6. 法務・安全・同意（最重要リスクを先頭に）

> **公開前に日本法の弁護士レビュー必須。「[要専門家確認]」は確定なしに実装・公開しない。**

このサービスは **2 つの侵害エンジン**を内包する: **声エンジン**（他人の声の無断公開＝なりすまし/パブリシティ権/ディープフェイク）と **楽曲エンジン**（変換元が著作権楽曲＝原盤権/著作権/実演家の権利）。

### MVP で外せない P0 ブロッカー（改訂）

1. **公開前モデレーション必須・自動公開しない（C-致命/重要対応）**:
   - **MVP は運営手動キュレーション公開**。`voice_models` は `moderation_status='pending'` から運営が `approved` にした時のみ `published` に遷移。**セルフ公開 UI は MVP で作らない**。著名人・他人の声は公開された瞬間に拡散・炎上するため、事後テイクダウンに依存しない。

2. **本人性担保の循環脆弱性への対処（C-致命対応）**:
   - 同意録音（サーバ動的フレーズ＋当日日付＋同意文言）は**必要条件だが十分条件ではない**。攻撃者は他人の声の学習データで指定フレーズを生成（＝まさに本サービスの声変換）して同意録音を偽装でき、声紋照合も両方偽造音声なら一致する。**サービス自身がなりすまし同意の生成器になる**。
   - 対処: **(1) 収益受領者は eKYC（顔写真付き本人確認）必須に前倒し**（未確認は「公開可・収益保留」ではなく MVP では公開も保留）、**(2) 高リスク（著名人類似）はモデレーション必須**、**(3) v1 でリアルタイム性のあるチャレンジ（ランダム数列の即時読み上げ）＋ライブネス検出**（`voice_consents.liveness_passed`）。

3. **原盤の無断利用を止める（B-致命対応・公開ゲート二層化）**:
   - **yt-dlp 原曲自動 DL を公開版から除外**（`POST /api/cover/download` 無効化/開発限定）。入口は権利を持つ/許諾済み音源のアップロードのみ。アップロード時に権利表明保証＋禁止用途同意（`source_tracks.rights_attested`）。
   - **音声フィンガープリント照合による流入時ブロックを v1 必須に格上げ**（`fp_match_status`）。
   - **公開ゲート二層化**: 公開（`visibility=public`）できるのは権利クリア音源（`rights_status IN owned/licensed/public_domain` かつ `fp_match_status='clear'`）のみ。**私的変換は非公開固定**。
   - 「サービスが原盤を取得・加工して提供」だとプロバイダ責任制限が及ばない恐れ。JASRAC/NexTone は詞曲のみ管理で**原盤権はカバーしない**。**[要専門家確認]**

4. **公開カバーの音楽著作権許諾フロー（B-重要対応・新設）**:
   - 「カバーを公開・再生して広告を載せる」＝公衆送信である以上、**詞曲の利用許諾（NexTone/JASRAC の動画投稿サービス契約類似）が別途必要**。広告収益を載せるなら包括契約の対象範囲も要確認。**この許諾フローを法務 P0 として明記**。**[要専門家確認]**

5. **通報・削除（ノーティス&テイクダウン）窓口（v1 ゲート、MVP は招待制で緩和）**:
   - MVP は**招待制・運営審査公開**のため通報窓口は最小（運営直連絡）で可。**一般公開（v1）の必須ゲート**として、全モデル/全カバーに通報導線（なりすまし/著作権/パブリシティ・名誉毀損/わいせつ・未成年）、受領→高リスク自動仮非公開→反証→判断、`audit_log` 証跡、再アップロードを fingerprint/ハッシュでブロック。**[要専門家確認]**

6. **規約一式＋年齢ゲート**:
   - 利用規約・プライバシーポリシー・コンテンツガイドライン・提供者規約（弁護士レビュー済み）。**13 歳未満不可、18 歳未満は声の公開・収益受領を制限**。**法務系は実装ptと外部レビュー期間（カレンダー）を分離見積もり（E-重要対応）**。

### その他の P0〜P1
- **セキュリティ前提（P0）**: `CORS allow_origins=["*"]` 撤廃、パストラバーサル/サニタイズ全面修正（`/api/audio` の `startswith` 防御は正規化が甘い・`create_speaker` のみサニタイズ・`delete_*` 系は無防備）、`/api/audio` の認可（他人ファイルの試聴・削除遮断）。
- **ディープフェイク防止（P0 規約 / MVP 技術一部前倒し）**: 規約で用途制限明文化。**「AI 生成（音声変換）」明示と出力メタへの生成元記録は MVP（`cover_outputs.provenance`・`is_ai_generated`、`core.mix`/`convert_remote` 出力直後が挿入点、C-軽微対応）**。電子透かし本格版（C2PA 相当二層）は v1。
- **個人情報・越境（P0 開示）**: 声＝個人情報として扱う。**声紋ベクトルの保存は法的結論（要配慮性・保持期間・越境）が出るまで実装しない（B-重要対応）**。MVP から実 GPU/マネージド GPU を国内/明示リージョンで運用し、Colab＝海外送信の越境問題を回避。削除権は派生物・声紋・キャッシュ・成果物まで到達（§3 カスケード方針）。
- **eKYC（P0 に前倒し）**: 収益受領者は本人確認必須（C-致命の対処の一部）。

### コンプラがアーキを規定する
同意・権利・通報・削除・監査を成立させるには **ユーザーID・RDB・監査ログが前提**。これが MVP で DB を最優先にする理由。

---

## 7. 段階的ロードマップ（再縮約・E対応）

作業量目安: S=1〜2pt / M=3〜5pt / L=8〜13pt / XL=20pt+（1pt≒1人日）。**法務系は実装ptと外部レビュー期間（カレンダー週）を分離して記載**。

### MVP（招待制クローズドβ・価値ループの実在証明） 約 40〜52pt / 2〜2.7人月＋法務外部レビュー 3〜5週（並走）

**スコープを「招待制・運営審査公開・最小計測」に再縮約（E-重要対応）。** セルフ公開UI・声紋照合・通報窓口・同意録音フローは v1 ゲートへ後ろ倒し。

| ID | チケット | 規模 | 依存 |
|---|---|---|---|
| INFRA-1 | Postgres+Alembic+docker-compose 整備 | M | — |
| DB-1 | スキーマ: users/voice_models/voice_consents/datasets/source_tracks/cover_jobs/cover_outputs/jobs/play_events（§3改訂DDL） | M | INFRA-1 |
| DB-2 | 識別子 UUID 統一・物理パスを `users/<id>/` 体系へ | M | DB-1 |
| AUTH-1 | メール+パスワード登録/ログイン（JWT）＋**招待制ゲート（`is_invited`）** | M | DB-1 |
| AUTH-2 | 全 `/api/*` に認可ミドルウェア＋所有者チェック一律適用 | M | AUTH-1 |
| SEC-1 | CORS 限定化＋パストラバーサル/サニタイズ全面修正（`/api/audio` 正規化・`delete_*`防御） | S | AUTH-2 |
| CORE-0 | `core.py` をストレージ抽象越しの純粋ロジックに切り出し（ロジック温存・**yt-dlp 切り離し**） | M | DB-2 |
| VOICE-1 | `import_voice`/学習をユーザー紐付けに改修 | M | CORE-0, AUTH-2 |
| VOICE-2 | 声モデル公開メタ＋**公開前承認（`moderation_status`→運営手動 `approved`）** | S | VOICE-1 |
| VOICE-3 | **運営審査済み**公開声の一覧 API（新着順）＋一覧 UI（セルフ公開UIは作らない） | S | VOICE-2 |
| COVER-1 | 音源アップロード経路確立（**yt-dlp 除去**・バリデーション・**公開ゲート二層化の private 固定**） | S | CORE-0 |
| COVER-2 | **分離は CPU 据え置き**→公開声選択→変換→ミックスをユーザー文脈で通す | M | COVER-1, VOICE-3 |
| COVER-3 | カバー保存・再生・DL（所有者＋使用声 ID 紐付け・`provenance`/`is_ai_generated` 記録） | S | COVER-2 |
| JOB-1 | `jobs.py` を DB 永続＋単一ワーカー直列に置換（`FOR UPDATE SKIP LOCKED`） | M | DB-1 |
| JOB-2 | **マネージドGPU(Modal)または運営実GPU**へ投入（`colab.py` は **HTTPプロトコルのみ流用・文言/同時実行を新実装で置換**） | M | JOB-1 |
| ADS-1 | 再生プレイヤー＋広告枠1種（固定） | S | COVER-3 |
| TRACK-1 | `play_events` 記録（cover/voice/listener・`is_valid` 可変設計）＋簡易自己再生除外 | M | ADS-1 |
| TRACK-2 | 提供者ダッシュボード（使用回数・再生数の表示のみ） | S | TRACK-1 |
| LEGAL-1 | 利用規約（招待制範囲）＋年齢ゲート＋運営直連絡窓口（最小）＋**「AI生成」明示** | S | DB-1 |
| OPS-1 | 本番デプロイ（単一 VM/PaaS）・HTTPS・バックアップ・ログ | M | — |

**外部リードタイム（並走・人日に乗らない）**: 規約一式の弁護士レビュー（3〜5週）、**資金決済法該当性の法的結論（PAY-1 ゲート・v1 着手前まで）**、音楽著作権許諾フローの照会開始。

**MVP でやらない**: yt-dlp、検索/タグ/プロフィール、**金銭支払い**、**セルフ公開UI**、**声紋照合**、**同意録音フロー（v1ゲート）**、**通報窓口の作り込み（v1ゲート）**、複数GPU/オートスケール、CDN/署名URL本格運用（単一バケット可）、ハモリモデル選択UI、本格電子透かし。

**MVP KPI**: 価値ループ完走率 ≥ 40%／公開声の他人利用率 ≥ 30%／**変換 投入→完了 中央値 ≤ 10分（単一GPU直列で現実的か要再検証。順番待ち○人表示で期待値調整）**・失敗率 ≤ 10%／`play_events` が提供者あたり平均 ≥ N 件。

### v1（一般公開・マーケット成立・少額還元） 約 90〜120pt / 4.5〜6人月＋外部レビュー継続

**v1 ゲート（着手前の必須条件）**: 資金決済法の法的結論（PAY系）／音楽著作権許諾フロー確立／声紋保存の法的結論（保存可否・保持期間・越境）。

主要チケット: STORE-1 R2移行(L)・STORE-2 CDN+署名URL(M)・**FP-1 音声フィンガープリント照合・流入ブロック(L,必須)**・**CONSENT-1 同意録音フロー＋ライブネス＋声紋照合(L)**・**MOD-1 公開前モデレーション＋通報/テイクダウン窓口(L)**・MKT-1 メタ拡充(M)・MKT-2 検索/絞り込み/人気順(L)・MKT-3 提供者プロフィール(M)・QUEUE-1 Redis+Arq 永続キュー+ワーカー分離(L)・QUEUE-2 複数GPUワーカー(Modal)+ウォームmin=1+リトライ/冪等(L)・SSE-1 進捗を SSE 化(M)・ADS-2 アドネットワーク連携+視認計測(M)・**PAY-1 按分エンジン（三段台帳・allocations比率スナップショット・is_valid再評価窓）(L,要資金決済法ゲート)**・PAY-2 Stripe Connect+支払管理+最低額繰越+死蔵失効規定(L)・LEGAL-2 権利申告/テイクダウン/来歴+電子透かし二層(L)・**KYC-1 収益受領者eKYC(L)**・AUTH-3 OAuth/再設定/通知(M)・OPS-2 監視/監査(ロール分離・ハッシュチェーン)/quota/レート制限(L)。

**v1 KPI**: 4週継続率、検索ファネル転換率、**1再生あたり 広告収益−還元−GPU原価 ≥ 0 へ接近**、実際に少額支払いできた提供者数、**FP照合の侵害ブロック率・モデレーション承認リードタイム**。

### v2（商用スケール・収益最適化・コンプラ堅牢化） 約 130pt+ / 6人月+（外部専門家依存大）

SCALE-1 GPU オートスケール+課金レーン+専有/サーバーレスハイブリッド(XL)・ADS-3 ターゲティング/複数面(L)・PAY-3 自動支払い+源泉/インボイス/税務(XL,要税理士)・PAY-4 提供者収益ダッシュボード(M)・TRUST-1 リアルタイムチャレンジ/なりすまし検知強化(L)・LEGAL-3 権利者連携/情報流通PF対処法対応(L)・DISCO-1 レコメンド/ランキング/フォロー(L)・OPS-3 マルチリージョン/ライフサイクル(L)・公開ページ SSR/SSG。

---

## 8. 今すぐ着手する最初の 3 ステップ

### ステップ 1 — DB と識別子の土台を作る（INFRA-1 + DB-1 + DB-2）

docker-compose に Postgres/Redis/MinIO を立て、Alembic を初期化。**最初のマイグレーション**で MVP 最小テーブルを作る。**CHECK 制約・部分ユニーク・拡張・トリガは autogenerate に頼らず手書き**する。以下は MVP に必要な最小テーブルの実 DDL（`0001_init`、改訂点を反映: `users.is_invited` / `voice_models.moderation_status` 公開前承認 / 声紋列は作らない / `source_tracks` 公開ゲート列 / `cover_outputs.provenance` / `play_events.is_valid` 可変）。

```sql
-- ===== 0001_init (MVP 最小スキーマ) =====
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

-- users（招待制ゲート・eKYC・年齢）
CREATE TABLE users (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email           citext NOT NULL,
  email_verified_at timestamptz,
  password_hash   text,
  handle          citext NOT NULL,
  display_name    text NOT NULL DEFAULT '',
  role            text NOT NULL DEFAULT 'user'
                  CHECK (role IN ('user','provider','moderator','admin')),
  status          text NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active','suspended','banned','deleted')),
  is_invited      boolean NOT NULL DEFAULT false,
  kyc_status      text NOT NULL DEFAULT 'none'
                  CHECK (kyc_status IN ('none','pending','verified','rejected')),
  birthdate       date,
  age_verified_at timestamptz,
  country         char(2) NOT NULL DEFAULT 'JP',
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  deleted_at      timestamptz
);
CREATE UNIQUE INDEX uq_users_email  ON users (email)  WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX uq_users_handle ON users (handle) WHERE deleted_at IS NULL;
CREATE TRIGGER trg_users_updated BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- voice_models（公開前承認・還元率）
CREATE TABLE voice_models (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  provider_user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  name             text NOT NULL,
  slug             citext NOT NULL,
  description      text NOT NULL DEFAULT '',
  tags             text[] NOT NULL DEFAULT '{}',
  language         text NOT NULL DEFAULT 'ja',
  engine           text NOT NULL DEFAULT 'rvc' CHECK (engine IN ('rvc','sbv2')),
  sample_rate      int NOT NULL DEFAULT 40000
                   CHECK (sample_rate IN (16000,32000,40000,44100,48000)),
  has_index        boolean NOT NULL DEFAULT false,
  pth_object_key   text,
  index_object_key text,
  visibility       text NOT NULL DEFAULT 'private'
                   CHECK (visibility IN ('private','unlisted','public')),
  status           text NOT NULL DEFAULT 'draft'
                   CHECK (status IN ('draft','training','ready','published',
                                     'rejected','disabled','deleted')),
  moderation_status text NOT NULL DEFAULT 'pending'   -- MVP:公開前承認必須
                   CHECK (moderation_status IN ('pending','approved','flagged','removed')),
  revenue_share_bp int NOT NULL DEFAULT 5000
                   CHECK (revenue_share_bp BETWEEN 0 AND 10000),
  use_count        bigint NOT NULL DEFAULT 0,
  play_count       bigint NOT NULL DEFAULT 0,
  published_at     timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  deleted_at       timestamptz
);
CREATE UNIQUE INDEX uq_vm_provider_slug ON voice_models (provider_user_id, slug)
  WHERE deleted_at IS NULL;
CREATE INDEX ix_vm_public ON voice_models (visibility, status, published_at DESC)
  WHERE deleted_at IS NULL AND visibility='public' AND status='published';
CREATE INDEX ix_vm_tags ON voice_models USING gin (tags);
CREATE TRIGGER trg_vm_updated BEFORE UPDATE ON voice_models
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- voice_consents（声紋列は法的結論まで作らない）
CREATE TABLE voice_consents (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  voice_model_id   uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  user_id          uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  consent_type     text NOT NULL
                   CHECK (consent_type IN ('self_voice','third_party_rights','synthetic')),
  is_own_voice     boolean NOT NULL,
  status           text NOT NULL DEFAULT 'active'
                   CHECK (status IN ('active','revoked','expired','superseded')),
  consent_text_version text NOT NULL,
  consent_phrase   text,
  consent_audio_key text,
  liveness_passed  boolean,
  agreed_at        timestamptz NOT NULL,
  agreed_ip        inet,
  evidence         jsonb NOT NULL DEFAULT '{}',
  revoked_at       timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_vc_active ON voice_consents (voice_model_id) WHERE status='active';
CREATE TRIGGER trg_vc_updated BEFORE UPDATE ON voice_consents
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- datasets / dataset_files（analyze()/import_voice メタ）
CREATE TABLE datasets (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id  uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  voice_model_id uuid REFERENCES voice_models(id) ON DELETE SET NULL,
  name           text NOT NULL,
  status         text NOT NULL DEFAULT 'collecting'
                 CHECK (status IN ('collecting','ready','locked','deleted')),
  total_files    int NOT NULL DEFAULT 0,
  total_seconds  numeric(10,2) NOT NULL DEFAULT 0,
  sample_rate    int NOT NULL DEFAULT 44100,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  deleted_at     timestamptz
);
CREATE TRIGGER trg_ds_updated BEFORE UPDATE ON datasets
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE dataset_files (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  dataset_id   uuid NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
  object_key   text NOT NULL,
  duration_sec numeric(10,2),
  sample_rate  int,
  channels     smallint,
  peak         numeric(6,4),
  is_clean     boolean,
  clean_method text CHECK (clean_method IN
               ('roformer+clean','demucs+clean','format-only','raw')),
  created_at   timestamptz NOT NULL DEFAULT now(),
  deleted_at   timestamptz
);

-- source_tracks（yt-dlp除外・公開ゲート二層化・FP照合）
CREATE TABLE source_tracks (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  uploaded_by       uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  title             text NOT NULL,
  source_type       text NOT NULL DEFAULT 'upload'
                    CHECK (source_type IN ('upload','url')),
  rights_status     text NOT NULL DEFAULT 'unknown'
                    CHECK (rights_status IN
                    ('unknown','owned','licensed','public_domain','infringing')),
  rights_attested   boolean NOT NULL DEFAULT false,
  is_publishable    boolean NOT NULL DEFAULT false,
  fingerprint       bytea,
  fp_match_status   text NOT NULL DEFAULT 'none'
                    CHECK (fp_match_status IN ('none','clear','matched_blocked')),
  source_object_key text, vocal_key text, inst_key text,
  full_vocal_key    text, harmony_key text,
  separation_status text NOT NULL DEFAULT 'none'
                    CHECK (separation_status IN ('none','running','done','error')),
  karaoke_model     text NOT NULL DEFAULT 'none'
                    CHECK (karaoke_model IN ('none','fast','balanced','best')),
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  deleted_at        timestamptz
);
CREATE TRIGGER trg_st_updated BEFORE UPDATE ON source_tracks
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- cover_jobs（CONVERT_DEFAULTS を CHECK で固定。実コードと一致確認済み）
CREATE TABLE cover_jobs (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  source_track_id uuid NOT NULL REFERENCES source_tracks(id) ON DELETE RESTRICT,
  voice_model_id  uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  pitch           int NOT NULL DEFAULT 0,
  index_rate      numeric(4,3) NOT NULL DEFAULT 0.700 CHECK (index_rate BETWEEN 0 AND 1),
  protect         numeric(4,3) NOT NULL DEFAULT 0.400 CHECK (protect BETWEEN 0 AND 0.5),
  volume_envelope numeric(4,3) NOT NULL DEFAULT 0.250 CHECK (volume_envelope BETWEEN 0 AND 1),
  status          text NOT NULL DEFAULT 'queued'
                  CHECK (status IN ('queued','running','done','error','canceled')),
  converted_key   text,
  revenue_share_bp int NOT NULL DEFAULT 5000,   -- 生成時参考値（台帳確定値は royalty_ledger）
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE TRIGGER trg_cj_updated BEFORE UPDATE ON cover_jobs
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- cover_outputs（還元の起点・AI生成明示・来歴）
CREATE TABLE cover_outputs (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  cover_job_id    uuid NOT NULL REFERENCES cover_jobs(id) ON DELETE RESTRICT,
  user_id         uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  voice_model_id  uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT, -- 還元の起点・不変
  source_track_id uuid NOT NULL REFERENCES source_tracks(id) ON DELETE RESTRICT,
  title           text NOT NULL,
  vocal_gain_db   numeric(5,2) NOT NULL DEFAULT 0,
  inst_gain_db    numeric(5,2) NOT NULL DEFAULT 0,
  output_key      text NOT NULL,
  cdn_url         text,
  is_ai_generated boolean NOT NULL DEFAULT true,
  provenance      jsonb NOT NULL DEFAULT '{}',   -- 生成元モデル/ソース/watermark_id
  visibility      text NOT NULL DEFAULT 'private'
                  CHECK (visibility IN ('private','unlisted','public')),
  moderation_status text NOT NULL DEFAULT 'pending'
                  CHECK (moderation_status IN ('pending','approved','flagged','removed')),
  play_count      bigint NOT NULL DEFAULT 0,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  deleted_at      timestamptz
);
CREATE TRIGGER trg_co_updated BEFORE UPDATE ON cover_outputs
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- jobs（in-memory jobs.py の永続化。{status,message,result,error} 互換）
CREATE TABLE jobs (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         uuid REFERENCES users(id),
  kind            text NOT NULL
                  CHECK (kind IN ('download','separate','import_voice','train','convert','mix')),
  target_type     text, target_id uuid,
  status          text NOT NULL DEFAULT 'queued'
                  CHECK (status IN ('queued','running','done','error','canceled')),
  message         text NOT NULL DEFAULT '開始しています…',
  params          jsonb NOT NULL DEFAULT '{}',
  result          jsonb,
  error           text,
  priority        int NOT NULL DEFAULT 0,
  attempts        int NOT NULL DEFAULT 0,
  max_attempts    int NOT NULL DEFAULT 3,
  idempotency_key text,
  queued_at       timestamptz NOT NULL DEFAULT now(),
  started_at      timestamptz,
  finished_at     timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_jobs_idem ON jobs (idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX ix_jobs_queue ON jobs (status, priority DESC, queued_at) WHERE status='queued';
CREATE TRIGGER trg_jobs_updated BEFORE UPDATE ON jobs
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- play_events（還元原資。is_valid は可変・再評価世代を持つ）
CREATE TABLE play_events (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cover_output_id  uuid NOT NULL REFERENCES cover_outputs(id) ON DELETE RESTRICT,
  voice_model_id   uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT, -- 生成時コピー・不変
  listener_user_id uuid REFERENCES users(id),
  is_valid         boolean NOT NULL DEFAULT true,   -- 可変。締め前バッチで再評価
  valid_eval_at    timestamptz,
  valid_eval_gen   int NOT NULL DEFAULT 0,
  ms_played        int,
  client_signals   jsonb NOT NULL DEFAULT '{}',
  occurred_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_pe_voice ON play_events (voice_model_id, occurred_at);
CREATE INDEX ix_pe_revalidate ON play_events (valid_eval_gen, occurred_at);
```

`downgrade()` は依存逆順で全テーブル DROP し、`set_updated_at()` を `DROP FUNCTION` する。この 1 本で「ファイル存在＝状態」を捨て、UUID 識別子・所有権列（`*_user_id`）・公開前承認・公開ゲート・監査の土台が乗る。

### ステップ 2 — `core.py` を純粋ロジックとして切り出す（CORE-0）

`core.py` の `analyze` / `import_voice` / `_to_clean_mono` / `separate_cover` / `mix` を、ローカルパス前提から「**ストレージ抽象（get/put でバイト列を授受）**」越しの純粋関数に整える。ロジックは一切変えず、`core.VOICE_COVER`（`parents[2]` 相対）依存と「名前＝保存先」だけを剥がす。**`separate_cover` は MVP では CPU 据え置きのまま抽象越しに呼ぶ（GPU 化しない）**。**yt-dlp 系（`download`）はこの時点で公開経路から切り離す**。出力直後（`mix`/`convert_remote` の結果）に **`provenance`/`is_ai_generated`/「AI生成」明示メタを付与する挿入点**を設ける。

### ステップ 3 — 認証・所有権ゲートと永続ジョブを通す（AUTH-1/2 + SEC-1 + JOB-1 + JOB-2）

1. **AUTH-1/2 + SEC-1**: メール+パスワード登録/ログイン（JWT）＋**招待制ゲート（`is_invited`）**を実装。全 `/api/*` に認可ミドルウェア＋所有者チェックを一律適用。同時に **`CORS *` 撤廃**、**`/api/audio` を `startswith` ではなくパス正規化（`realpath` 比較）＋所有権チェック**で防御、`delete_*` 系の無防備を塞ぎ、`create_speaker` 以外もサニタイズを通す。
2. **JOB-1**: `jobs.py` の in-memory `_jobs` 辞書を **Postgres `jobs` テーブル＋単一ワーカー直列実行**に置換（`WHERE status='queued' ORDER BY priority DESC, queued_at FOR UPDATE SKIP LOCKED`）。フロントの `useJob()` ポーリングは**無改修で動く**。
3. **JOB-2**: GPU 投入先を **マネージドGPU(Modal) または運営実GPU(常時起動GPU付きVM)** とする。`colab.py` からは **zip→job→poll→DL の HTTP プロトコルのみ流用**し、**Colab 実体・`_poll` の人間向け文言（「②セルを再実行しないで」）・`_uploaded` のプロセス内 `set`・単一モデルスロット前提は新ワーカー実装で置換**する。**分離は CPU、声変換のみ GPU レーン**。

ここまでで「**招待ユーザーがログインして・自分のデータだけ操作でき・サーバ再起動でジョブが消えず・Colab に依存しない**」状態になり、VOICE-*/COVER-*/TRACK-* の価値ループ実装（運営審査公開・最小計測）に進める。

---

参照した実装ファイル（絶対パス）:
- `c:\Users\ideia\Desktop\myproject\sbv2-test\voice_cover\app\backend\main.py`（CORS `*`・`/api/audio` の `startswith` 防御・`/api/cover/download`・`delete_*` 系が無防備・`create_speaker` のみサニタイズ）
- `c:\Users\ideia\Desktop\myproject\sbv2-test\voice_cover\app\backend\core.py`（`analyze`/`import_voice`/`_to_clean_mono`/`separate_cover`（CPU実装）/`mix`/`CONVERT_DEFAULTS`（計画のCHECKと一致）/`KARAOKE_MODELS`/`SR`/`total_epoch=300`）
- `c:\Users\ideia\Desktop\myproject\sbv2-test\voice_cover\app\backend\colab.py`（`train_remote`/`convert_remote`/`_poll`（404人間向け文言）・`_uploaded`プロセス内set・同期ブロッキング・単一モデルスロット前提。HTTPプロトコルのみ流用）
- `c:\Users\ideia\Desktop\myproject\sbv2-test\voice_cover\app\backend\jobs.py`（in-memory `_jobs` 辞書・揮発・`{status,message,result,error}`）
- `c:\Users\ideia\Desktop\myproject\sbv2-test\voice_cover\app\frontend\src\lib\api.ts`, `App.tsx`, `pages\Cover.tsx`（UI 流用・`useJob()` ポーリングは無改修）
"""0001_init — MVP最小スキーマ（手書きDDL・スキーマの正本）

前提: 拡張 pgcrypto / citext は bootstrap.sql（superuser）で作成済みであること。
本マイグレーションはトリガ関数と全テーブルを作る。

Revision ID: 0001
Revises:
Create Date: 2026-06-28
"""
from __future__ import annotations

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


UPGRADE_SQL = r"""
-- updated_at を自動更新するトリガ関数
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================ users
CREATE TABLE users (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email             citext NOT NULL,
  email_verified_at timestamptz,
  password_hash     text,
  handle            citext NOT NULL,
  display_name      text   NOT NULL DEFAULT '',
  avatar_url        text,
  role              text   NOT NULL DEFAULT 'user'
                    CHECK (role IN ('user','provider','moderator','admin')),
  status            text   NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','suspended','banned','deleted')),
  is_invited        boolean NOT NULL DEFAULT false,        -- MVP=招待制ゲート
  kyc_status        text   NOT NULL DEFAULT 'none'
                    CHECK (kyc_status IN ('none','pending','verified','rejected')),
  birthdate         date,
  age_verified_at   timestamptz,
  country           char(2) NOT NULL DEFAULT 'JP',
  locale            text   NOT NULL DEFAULT 'ja-JP',
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  deleted_at        timestamptz
);
CREATE UNIQUE INDEX uq_users_email  ON users (email)  WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX uq_users_handle ON users (handle) WHERE deleted_at IS NULL;
CREATE TRIGGER trg_users_updated BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================ voice_models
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
  moderation_status text NOT NULL DEFAULT 'pending'        -- MVP=公開前承認必須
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

-- ============================================================ datasets
CREATE TABLE datasets (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id    uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  voice_model_id   uuid REFERENCES voice_models(id) ON DELETE SET NULL,
  name             text NOT NULL,
  total_seconds    numeric(10,3) NOT NULL DEFAULT 0,
  status           text NOT NULL DEFAULT 'collecting'
                   CHECK (status IN ('collecting','ready','training','archived','deleted')),
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  deleted_at       timestamptz
);
CREATE INDEX ix_datasets_owner ON datasets (owner_user_id) WHERE deleted_at IS NULL;
CREATE TRIGGER trg_datasets_updated BEFORE UPDATE ON datasets
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================ dataset_files
CREATE TABLE dataset_files (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  dataset_id        uuid NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
  object_key        text NOT NULL,                          -- 保存先キー(将来R2)。MVPはローカルパス可
  original_filename text NOT NULL DEFAULT '',
  duration_sec      numeric(10,3),
  sample_rate       int,
  created_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_dataset_files_dataset ON dataset_files (dataset_id);

-- ============================================================ voice_consents
-- 本人同意。声紋(fingerprint)列は法的結論が出るまで作らない（v1で追加）。
CREATE TABLE voice_consents (
  id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  voice_model_id       uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  user_id              uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  consent_type         text NOT NULL
                       CHECK (consent_type IN ('self_voice','third_party_rights','synthetic')),
  is_own_voice         boolean NOT NULL,
  status               text NOT NULL DEFAULT 'active'
                       CHECK (status IN ('active','revoked','expired','superseded')),
  consent_text_version text NOT NULL,
  consent_phrase       text,
  consent_audio_key    text,
  liveness_passed      boolean,
  agreed_at            timestamptz NOT NULL,
  agreed_ip            inet,
  evidence             jsonb NOT NULL DEFAULT '{}',
  revoked_at           timestamptz,
  created_at           timestamptz NOT NULL DEFAULT now(),
  updated_at           timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_vc_active ON voice_consents (voice_model_id) WHERE status='active';
CREATE TRIGGER trg_vc_updated BEFORE UPDATE ON voice_consents
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================ source_tracks
-- 変換元の曲。公開ゲートをDBレベルでも担保(防御の二層目)。
CREATE TABLE source_tracks (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id     uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  title             text NOT NULL DEFAULT '',
  original_filename text NOT NULL DEFAULT '',
  object_key        text,
  duration_sec      numeric(10,3),
  sample_rate       int,
  rights_status     text NOT NULL DEFAULT 'unknown'
                    CHECK (rights_status IN ('owned','licensed','public_domain','unknown')),
  rights_attested   boolean NOT NULL DEFAULT false,
  fingerprint       bytea,
  fp_match_status   text NOT NULL DEFAULT 'none'
                    CHECK (fp_match_status IN ('none','clear','matched_blocked')),
  visibility        text NOT NULL DEFAULT 'private'
                    CHECK (visibility IN ('private','unlisted','public')),
  status            text NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','blocked','deleted')),
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  deleted_at        timestamptz,
  -- 公開ゲート二層化: public は権利クリア かつ 指紋クリア かつ 権利表明済みのときだけ許可
  CONSTRAINT ck_source_tracks_public_gate CHECK (
    visibility <> 'public' OR (
      rights_status IN ('owned','licensed','public_domain')
      AND fp_match_status = 'clear'
      AND rights_attested = true
    )
  )
);
CREATE INDEX ix_source_tracks_owner ON source_tracks (owner_user_id) WHERE deleted_at IS NULL;
CREATE TRIGGER trg_source_tracks_updated BEFORE UPDATE ON source_tracks
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================ jobs
-- in-memory jobs.py を置き換える永続ジョブ。単一ワーカーが SKIP LOCKED で取り出す。
CREATE TABLE jobs (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  type         text NOT NULL
               CHECK (type IN ('import_voice','train','separate','convert','mix')),
  status       text NOT NULL DEFAULT 'queued'
               CHECK (status IN ('queued','running','done','error','canceled')),
  priority     int  NOT NULL DEFAULT 100,
  user_id      uuid REFERENCES users(id) ON DELETE SET NULL,
  payload      jsonb NOT NULL DEFAULT '{}',
  message      text  NOT NULL DEFAULT '',
  result       jsonb,
  error        text,
  attempts     int  NOT NULL DEFAULT 0,
  queued_at    timestamptz NOT NULL DEFAULT now(),
  started_at   timestamptz,
  finished_at  timestamptz,
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now()
);
-- キュー取り出し用（queued を 優先度降順→投入順）
CREATE INDEX ix_jobs_queue ON jobs (priority DESC, queued_at) WHERE status='queued';
CREATE INDEX ix_jobs_user ON jobs (user_id, created_at DESC);
CREATE TRIGGER trg_jobs_updated BEFORE UPDATE ON jobs
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================ cover_jobs
-- 「この曲を この声で 変換して」という依頼。変換パラメータは現行 convert.json と一致。
CREATE TABLE cover_jobs (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  requester_user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  source_track_id   uuid NOT NULL REFERENCES source_tracks(id) ON DELETE RESTRICT,
  voice_model_id    uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  job_id            uuid REFERENCES jobs(id) ON DELETE SET NULL,
  pitch             int NOT NULL DEFAULT 0  CHECK (pitch BETWEEN -24 AND 24),
  index_rate        numeric(4,3) NOT NULL DEFAULT 0.700 CHECK (index_rate BETWEEN 0 AND 1),
  protect           numeric(4,3) NOT NULL DEFAULT 0.400 CHECK (protect BETWEEN 0 AND 0.5),
  volume_envelope   numeric(4,3) NOT NULL DEFAULT 0.250 CHECK (volume_envelope BETWEEN 0 AND 1),
  revenue_share_bp  int NOT NULL DEFAULT 5000              -- 生成時スナップショット(参考値)
                    CHECK (revenue_share_bp BETWEEN 0 AND 10000),
  status            text NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','running','done','error','canceled')),
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_cover_jobs_requester ON cover_jobs (requester_user_id, created_at DESC);
CREATE INDEX ix_cover_jobs_voice ON cover_jobs (voice_model_id);
CREATE TRIGGER trg_cover_jobs_updated BEFORE UPDATE ON cover_jobs
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================ cover_outputs
-- 完成カバー。voice_model_id は「還元の起点」であり後から変えない。
CREATE TABLE cover_outputs (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  cover_job_id      uuid NOT NULL REFERENCES cover_jobs(id) ON DELETE RESTRICT,
  requester_user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  voice_model_id    uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  source_track_id   uuid REFERENCES source_tracks(id) ON DELETE SET NULL,
  object_key        text,
  duration_sec      numeric(10,3),
  visibility        text NOT NULL DEFAULT 'private'
                    CHECK (visibility IN ('private','unlisted','public')),
  status            text NOT NULL DEFAULT 'ready'
                    CHECK (status IN ('ready','disabled','deleted')),
  moderation_status text NOT NULL DEFAULT 'pending'
                    CHECK (moderation_status IN ('pending','approved','flagged','removed')),
  provenance        jsonb NOT NULL DEFAULT '{}',           -- 生成元モデル/ソース/透かしID(C2PA相当)
  is_ai_generated   boolean NOT NULL DEFAULT true,
  play_count        bigint NOT NULL DEFAULT 0,
  published_at      timestamptz,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  deleted_at        timestamptz
);
CREATE INDEX ix_cover_outputs_requester ON cover_outputs (requester_user_id, created_at DESC)
  WHERE deleted_at IS NULL;
CREATE INDEX ix_cover_outputs_voice ON cover_outputs (voice_model_id);
CREATE INDEX ix_cover_outputs_public ON cover_outputs (visibility, status, published_at DESC)
  WHERE deleted_at IS NULL AND visibility='public' AND status='ready';
CREATE TRIGGER trg_cover_outputs_updated BEFORE UPDATE ON cover_outputs
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================ play_events
-- 再生計測（還元の原資データ）。is_valid は可変（事後再評価できる）。
CREATE TABLE play_events (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cover_output_id  uuid NOT NULL REFERENCES cover_outputs(id) ON DELETE RESTRICT,
  voice_model_id   uuid NOT NULL REFERENCES voice_models(id) ON DELETE RESTRICT,
  listener_user_id uuid REFERENCES users(id) ON DELETE SET NULL,
  is_valid         boolean NOT NULL DEFAULT true,          -- 事後再評価で更新されうる
  valid_eval_at    timestamptz,
  valid_eval_gen   int NOT NULL DEFAULT 0,                 -- 再評価世代（月次締め前に+1）
  ms_played        int,
  client_signals   jsonb NOT NULL DEFAULT '{}',
  occurred_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_pe_voice ON play_events (voice_model_id, occurred_at);
CREATE INDEX ix_pe_revalidate ON play_events (valid_eval_gen, occurred_at);
CREATE INDEX ix_pe_output ON play_events (cover_output_id);
"""


DOWNGRADE_SQL = r"""
DROP TABLE IF EXISTS play_events;
DROP TABLE IF EXISTS cover_outputs;
DROP TABLE IF EXISTS cover_jobs;
DROP TABLE IF EXISTS jobs;
DROP TABLE IF EXISTS source_tracks;
DROP TABLE IF EXISTS voice_consents;
DROP TABLE IF EXISTS dataset_files;
DROP TABLE IF EXISTS datasets;
DROP TABLE IF EXISTS voice_models;
DROP TABLE IF EXISTS users;
DROP FUNCTION IF EXISTS set_updated_at();
"""


def upgrade() -> None:
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute(DOWNGRADE_SQL)

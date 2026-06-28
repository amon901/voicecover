-- bootstrap.sql - one-time setup, run as superuser (postgres).
--   1) create app role  "voicecover"
--   2) create database  "voicecover" (owner = voicecover)
--   3) create extensions pgcrypto / citext (need superuser)
--
-- Pass the app DB password via a psql variable (do NOT hardcode it here):
--   psql -U postgres -h 127.0.0.1 -v app_password='YOUR_APP_PASSWORD' -f sql/bootstrap.sql
--
-- Use the SAME app_password in voice_cover/db/.env (DATABASE_URL).
-- NOTE: ASCII-only on purpose (psql/locale encoding safety).

CREATE ROLE voicecover LOGIN PASSWORD :'app_password';

CREATE DATABASE voicecover OWNER voicecover ENCODING 'UTF8' TEMPLATE template0;

\connect voicecover

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS citext;      -- case-insensitive email/handle

GRANT ALL ON SCHEMA public TO voicecover;

-- 初回起動時のみ、POSTGRES_DB（=voicecover）に対して自動実行される。
-- ロールと DB 本体は compose の POSTGRES_USER / POSTGRES_DB が作るので、
-- ここでは superuser 権限が要る「拡張の作成」だけを行う。
-- （ネイティブ版 ../../src/voicecover_db/sql/bootstrap.sql の CREATE EXTENSION 相当）

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS citext;      -- 大文字小文字を無視する email/handle

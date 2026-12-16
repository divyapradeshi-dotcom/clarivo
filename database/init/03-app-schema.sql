-- Clarivo AI - Application Schema (separated from business data in public)
-- Executed as superuser (clarivo_user)

CREATE SCHEMA IF NOT EXISTS app AUTHORIZATION app_user;

REVOKE ALL ON SCHEMA app FROM PUBLIC;
REVOKE ALL ON SCHEMA app FROM app_readonly;
GRANT ALL ON SCHEMA app TO app_user;

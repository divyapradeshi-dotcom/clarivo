-- Clarivo AI - Database Roles & Permissions
-- Passwords are set via environment variables during setup (never hardcoded here).

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'app_user') THEN
        CREATE ROLE app_user WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;
    END IF;

    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'app_readonly') THEN
        CREATE ROLE app_readonly WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;
    END IF;
END
$$;

-- Revoke default PUBLIC privileges on schema and database
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON DATABASE clarivo FROM PUBLIC;

-- Allow both roles to connect and use public schema
GRANT CONNECT ON DATABASE clarivo TO app_user, app_readonly;
GRANT USAGE ON SCHEMA public TO app_user, app_readonly;

-- A. app_user: SELECT, INSERT, UPDATE, DELETE on all tables + sequence usage
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO app_user;

-- B. app_readonly: strictly SELECT only
REVOKE CREATE ON SCHEMA public FROM app_readonly;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON ALL TABLES IN SCHEMA public FROM app_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO app_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO app_readonly;

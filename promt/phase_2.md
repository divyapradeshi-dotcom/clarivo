# Phase 2: FastAPI Foundation – Clarivo

You are working on my existing Clarivo project. Complete Phase 2 of the development roadmap.

## Important Instructions
1. First inspect the entire existing project structure.
2. Review Phase 1 files, especially:
   - `docker-compose.yml`
   - `.env`
   - `database/schema.sql`
   - Database initialization scripts
   - PostgreSQL configuration
3. Understand the existing database setup before making changes.
4. Do not delete, overwrite, or unnecessarily restructure existing files.
5. Reuse the existing PostgreSQL database and configuration.
6. Implement actual working functionality, not placeholder code.

## Task 2.1: FastAPI Application

Create a clean FastAPI backend structure.

Requirements:
- Create the FastAPI application entry point.
- Configure environment variables using `.env`.
- Use Pydantic Settings for configuration.
- Configure database connection settings.
- Implement a `/health` endpoint.

The health endpoint should return:
- API status
- Database connectivity status
- Application name

Example response:

{
  "status": "healthy",
  "database": "connected",
  "application": "Clarivo"
}

## Task 2.2: Two PostgreSQL Connections

Implement two separate database connections.

### Connection 1: Business Database (READ ONLY)
- Connect using the existing PostgreSQL business database.
- Use a dedicated read-only database user.
- Allow SELECT queries only.
- Prevent INSERT, UPDATE, DELETE, DROP, ALTER, and other write operations.
- Use SQLAlchemy with appropriate session management.

### Connection 2: Application Database (READ AND WRITE)
- Connect using a separate application database user.
- Allow SELECT, INSERT, UPDATE, and DELETE.
- Use SQLAlchemy with appropriate session management.
- Keep application data separate from business data where appropriate.

Important:
- Never use the same database credentials for both connections.
- Never expose database passwords in source code.
- Read credentials from `.env`.
- Do not weaken existing PostgreSQL security permissions.
- Verify read-only access at the PostgreSQL permission level, not just through application-level restrictions.

If the existing database roles or configuration need adjustments, inspect them and make only the necessary changes.

## Task 2.3: Pytest Setup

Configure pytest for backend testing.

Create tests for:

1. FastAPI application startup.
2. `/health` endpoint response.
3. Business database connection.
4. Application database connection.
5. Business database read-only restrictions.
6. Application database write functionality.

Use appropriate test fixtures and avoid modifying actual business data during testing.

## Suggested Project Structure

backend/
    app/
        __init__.py
        main.py
        config.py
        database/
            __init__.py
            business_db.py
            app_db.py
        routes/
            __init__.py
            health.py
    tests/
        __init__.py
        test_health.py
        test_database.py
    requirements.txt

Adapt this structure if the existing project already has a suitable organization.

## Docker Integration

Integrate FastAPI with the existing Docker Compose setup if appropriate.

- Ensure PostgreSQL starts before the API.
- Add health checks and service dependencies.
- Configure environment variables correctly.
- Ensure the API can connect to PostgreSQL using Docker service networking.
- Do not use localhost as the PostgreSQL hostname from inside the API container. Use the appropriate Docker service name.

## Final Verification

Run the following checks:

1. Start PostgreSQL successfully.
2. Start the FastAPI application.
3. Open `/health` and verify its response.
4. Verify the business database connection.
5. Verify the application database connection.
6. Confirm business database write operations are rejected.
7. Confirm application database write operations succeed.
8. Run pytest and ensure all tests pass.

## Final Deliverables

After implementation, provide:

- Files created and modified.
- Explanation of the two database connections.
- Environment variables required in `.env` (without exposing actual secrets).
- Commands to start the application.
- Commands to run tests.
- Test results.
- Any remaining issues.

Do not mark Phase 2 as complete unless both database connections work and the tests pass.

Work independently, debug errors, and complete the implementation.
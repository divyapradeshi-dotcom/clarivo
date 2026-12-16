# Phase 3: PostgreSQL Schema Extraction and Formatting

Implement Phase 3 of the Clarivo Text-to-SQL application.

## Objective
Build a dynamic schema extraction system that reads the actual PostgreSQL database structure and converts it into an LLM-friendly format.

## 1. Schema Introspection

Use PostgreSQL system catalogs and `information_schema` to dynamically extract:

- Schema names
- Table names
- Column names
- Column data types
- Nullable information
- Default values
- Primary keys
- Foreign keys and referenced tables/columns
- Unique constraints
- Check constraints
- Index information

Do not hardcode table names or column names.

## 2. Schema Description

Generate a structured representation for every table containing:

- Table name
- Column details
- Primary key information
- Foreign key relationships
- Constraints
- Optional table and column descriptions from PostgreSQL COMMENT metadata.

Use actual database metadata. Never invent descriptions or relationships.

## 3. LLM-Friendly Formatting

Create a schema formatter that converts the extracted metadata into readable text.

Example:

DATABASE: sales_db

TABLE: customers
- customer_id: INTEGER (PRIMARY KEY)
- customer_name: VARCHAR(100)
- email: VARCHAR(150)

TABLE: orders
- order_id: INTEGER (PRIMARY KEY)
- customer_id: INTEGER (FOREIGN KEY -> customers.customer_id)
- total_amount: DECIMAL(10,2)

RELATIONSHIPS:
- orders.customer_id -> customers.customer_id

## 4. FastAPI Integration

Create endpoints:

- GET /api/schema: Return extracted database schema in JSON.
- GET /api/schema/formatted: Return LLM-friendly formatted schema.
- POST /api/schema/refresh: Refresh schema metadata from PostgreSQL.

Follow the existing project architecture and naming conventions.

## 5. Database Requirements

- Use the existing PostgreSQL connection configuration.
- Respect the read-only database credentials for schema inspection.
- Do not modify, delete, or recreate existing database tables.
- Do not insert sample data.
- Do not change existing database records.
- Handle missing database connections and schema extraction errors properly.

## 6. Caching

- Cache extracted schema metadata.
- Refresh the cache when the refresh endpoint is called.
- Ensure the formatted schema is regenerated from refreshed metadata.

## 7. Testing

Test against the actual PostgreSQL database configured in this project.

Verify:
- All existing tables are discovered.
- All columns match PostgreSQL.
- Primary and foreign keys are correctly identified.
- Relationships are accurate.
- Formatted output matches the real database schema.
- API endpoints return correct responses.

## Completion Criteria

Phase 3 is complete only when:

1. Schema extraction works against the actual PostgreSQL database.
2. No tables or columns are hardcoded.
3. Primary and foreign keys are accurate.
4. LLM-friendly formatting works.
5. All three API endpoints work.
6. Tests confirm the output matches the real database.

Do not start Phase 4 or implement Text-to-SQL generation yet.

At the end, provide a summary of files created/modified, API endpoints, test results, and any unresolved issues.
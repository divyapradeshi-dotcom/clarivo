# Project: Clarivo AI
## Phase 1 – PostgreSQL Setup Using My Own Dataset (Olist)

Act as a Senior Data Engineer, PostgreSQL Database Architect, and Python Backend Engineer.

I am building Clarivo AI, an AI-powered Text-to-SQL application with a Context-Aware Clarification Engine.

For this project, I want to use my actual dataset, not randomly generated Faker data.

My selected dataset is the Olist Brazilian E-Commerce Public Dataset.

Dataset source:
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Your task is to complete Phase 1 by importing and configuring my actual dataset in PostgreSQL.

# 1. Inspect the Existing Project and Dataset

Before making changes:

- Inspect my existing project structure.
- Locate the dataset files in my project directory.
- Identify all CSV files.
- Inspect their column names, data types, row counts, missing values and duplicate records.
- Identify primary key candidates and foreign key relationships.
- Understand the relationships between the CSV files.

IMPORTANT:
- Do not generate synthetic data.
- Do not use Faker.
- Do not replace my dataset with sample data.
- Do not assume the dataset contains only five tables.
- Do not discard columns without explaining why.
- Do not modify the original CSV files.

If the dataset is not present, stop and tell me exactly where to place the downloaded files.

# 2. Dataset Profiling

Generate a dataset profiling report.

Include:

- CSV filename.
- Number of rows.
- Number of columns.
- Column names.
- Detected data types.
- Missing values.
- Duplicate records.
- Potential primary keys.
- Potential foreign keys.
- Relationships between tables.

Create:

DATASET_PROFILE.md

# 3. PostgreSQL Database Setup

Use:

- PostgreSQL 16.
- Docker Compose.
- Persistent Docker volume.
- Environment variables for credentials.
- PostgreSQL health check.
- Port 5432.

Create or update:

- docker-compose.yml
- .env
- .env.example
- .gitignore

Never expose passwords in source code or documentation.

# 4. Design PostgreSQL Schema Based on My Dataset

Design the database schema based on the actual CSV files.

Requirements:

- Create an appropriate PostgreSQL table for each relevant CSV file.
- Preserve the original dataset's columns and information.
- Select appropriate PostgreSQL data types.
- Identify primary keys.
- Establish valid foreign key relationships.
- Add indexes on frequently joined and filtered columns.
- Handle nullable fields correctly.
- Handle date and timestamp columns correctly.
- Avoid unnecessary data loss.

Do not force the dataset into a generic e-commerce schema.

Create:

database/schema.sql
DATABASE_DESIGN.md

Explain the relationships between all tables.

# 5. Import Actual CSV Data into PostgreSQL

Create a Python import script.

Suggested file:

database/import_data.py

Requirements:

- Use pandas and SQLAlchemy or psycopg.
- Read the original CSV files.
- Import each CSV into its corresponding PostgreSQL table.
- Preserve the original records.
- Handle NULL values correctly.
- Handle dates and timestamps correctly.
- Handle encoding issues.
- Use efficient bulk insertion.
- Use transactions.
- Report import progress.
- Print the number of successfully imported records per table.
- Detect and report failed rows instead of silently ignoring them.

Do not modify the original dataset files.

# 6. Create Separate Database Roles

Create two roles:

A. app_user
- Can SELECT, INSERT, UPDATE and DELETE.
- Used for administrative or data-import operations where needed.

B. app_readonly
- Can only SELECT.
- Used by the future AI Text-to-SQL engine.
- Cannot INSERT, UPDATE, DELETE, DROP, ALTER or TRUNCATE.
- Cannot create tables or modify the schema.
- Must not be a superuser or database owner.

Apply appropriate PostgreSQL GRANT and REVOKE permissions.

# 7. Database Verification

Verify:

1. PostgreSQL starts successfully.
2. All expected tables exist.
3. All CSV records are imported.
4. Imported row counts match the original CSV row counts.
5. Primary keys are valid.
6. Foreign key relationships are valid.
7. Indexes exist.
8. NULL values are handled correctly.
9. app_readonly can execute SELECT queries.
10. app_readonly cannot INSERT, UPDATE, DELETE or DROP.

Create:

DATABASE_VERIFICATION.md

# 8. Test SQL Queries

Run sample SQL queries using the actual dataset.

Include examples involving:

- SELECT and WHERE.
- ORDER BY and LIMIT.
- GROUP BY and aggregate functions.
- JOIN across multiple tables.
- COUNT, SUM and AVG.
- Date-based analysis.
- Subqueries.

Use real table and column names from the imported dataset.

Do not invent table or column names.

# 9. Final Project Structure

Keep the project organized.

Suggested structure:

text-to-sql-ai/
├── backend/
├── frontend/
├── database/
│   ├── init/
│   │   └── 02-roles.sql
│   ├── schema.sql
│   └── import_data.py
├── dataset/
│   └── original CSV files
├── .env
├── .env.example
├── .gitignore
├── docker-compose.yml
├── requirements.txt
├── DATASET_PROFILE.md
├── DATABASE_DESIGN.md
└── DATABASE_VERIFICATION.md

Adapt this structure if the existing project already has an organization.

# 10. Important Restrictions

- Do not use Faker.
- Do not create random records.
- Do not replace my dataset.
- Do not delete original CSV files.
- Do not build the frontend.
- Do not implement FastAPI APIs.
- Do not integrate Gemini, OpenAI or Groq.
- Do not generate SQL using an LLM.
- Do not implement the Clarification Engine.
- Do not start Phase 2.

# 11. Execution Rules

Work in small steps:

1. Inspect the dataset.
2. Show me the dataset profile.
3. Explain the proposed database schema.
4. Ask for my approval before importing data or making destructive changes.
5. Configure PostgreSQL.
6. Create tables.
7. Import the actual dataset.
8. Configure read-only permissions.
9. Run verification and SQL tests.
10. Generate documentation.

Do not silently skip errors.

If a CSV has a data-quality issue, explain it and propose a safe solution.

# Final Acceptance Criteria

Phase 1 is complete when:

- My actual dataset is imported into PostgreSQL.
- All relevant CSV files are represented in the database.
- Imported row counts are verified.
- Relationships and constraints are validated.
- Read-only permissions are tested.
- Sample analytical SQL queries execute successfully.
- Documentation is complete.

Stop after Phase 1 and wait for my approval before Phase 2.
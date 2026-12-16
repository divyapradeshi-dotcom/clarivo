# Clarivo AI — Project Status (`project.md`)

**Overview:** Clarivo AI is an AI-powered Text-to-SQL application with a Context-Aware Clarification Engine.  
**Current Phase:** Phase 1 — **Complete** (awaiting approval before Phase 2).

---

## 1. What Has Been Built in Phase 1

### 1.1 Dataset Placement & Profiling
- **Location:** `dataset/` (9 original Olist CSV files, **1,550,922** total rows, untouched).
- **Profiling Report:** [DATASET_PROFILE.md](DATASET_PROFILE.md) documenting row counts, column names, detected types, missing values, exact duplicates (`261,831` in geolocation), duplicate `review_id`s (`814` across different orders), primary key candidates, and foreign key integrity checks.

### 1.2 PostgreSQL 16 Docker & Environment Setup
- [docker-compose.yml](docker-compose.yml): PostgreSQL 16 (`clarivo_postgres`) on port `5432` with persistent volume `postgres_data` and `pg_isready` health check.
- [.env](.env) (git-ignored) and [.env.example](.env.example): Environment-driven database and role credentials.
- [.gitignore](.gitignore) and [requirements.txt](requirements.txt): Standard project hygiene and Python dependencies (`pandas`, `psycopg[binary]`, `sqlalchemy`, `python-dotenv`).

### 1.3 Database Schema & Roles
- [database/schema.sql](database/schema.sql): 9 tables (`customers`, `sellers`, `categories`, `products`, `orders`, `order_items`, `order_payments`, `order_reviews`, `geolocation`) with primary keys, 6 foreign key constraints, and 9 secondary indexes.
- [database/init/02-roles.sql](database/init/02-roles.sql): Least-privilege roles:
  - `app_user` (`SELECT`, `INSERT`, `UPDATE`, `DELETE`)
  - `app_readonly` (`SELECT` only; `INSERT`/`UPDATE`/`DELETE`/`DROP`/`ALTER`/`TRUNCATE`/`CREATE` blocked)
- [DATABASE_DESIGN.md](DATABASE_DESIGN.md): Full schema, entity relationship diagram, and role documentation.

### 1.4 Data Import & Verification
- [database/import_data.py](database/import_data.py): Transactional bulk `COPY` importer with NULL/timestamp/encoding handling and row-level error diagnostics. Imported all **1,550,922** rows with **0 failed rows**.
- [DATABASE_VERIFICATION.md](DATABASE_VERIFICATION.md): Verified exact row count parity across all 9 tables, primary/foreign keys, indexes, NULL handling, `app_readonly` restrictions, and 5 analytical SQL queries.

---

## 2. Next Step

Phase 1 is complete. Awaiting your approval before starting Phase 2.

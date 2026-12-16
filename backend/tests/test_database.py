import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.config import get_settings


def test_distinct_database_credentials() -> None:
    """Business and application connections must use distinct database users and passwords."""
    settings = get_settings()
    assert settings.BUSINESS_DB_USER != settings.APP_DB_USER
    assert settings.APP_READONLY_PASSWORD != settings.APP_USER_PASSWORD


def test_business_db_connection_and_select(business_db: Session) -> None:
    """Business DB connects as app_readonly and can execute SELECT queries."""
    current_user = business_db.execute(text("SELECT current_user")).scalar_one()
    assert current_user == "app_readonly"

    is_super = business_db.execute(
        text("SELECT rolsuper FROM pg_roles WHERE rolname = 'app_readonly'")
    ).scalar_one()
    assert is_super is False

    orders_count = business_db.execute(text("SELECT COUNT(*) FROM orders")).scalar_one()
    assert orders_count > 0


def test_app_db_connection(app_db: Session) -> None:
    """Application DB connects as app_user."""
    current_user = app_db.execute(text("SELECT current_user")).scalar_one()
    assert current_user == "app_user"


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO categories (product_category_name, product_category_name_english) VALUES ('_test_cat', '_test_cat')",
        "UPDATE categories SET product_category_name_english = 'hacked' WHERE product_category_name = 'agro_industria_e_comercio'",
        "DELETE FROM categories WHERE product_category_name = 'agro_industria_e_comercio'",
        "CREATE TABLE public.should_fail (id INT)",
        "DROP TABLE categories",
        "ALTER TABLE categories ADD COLUMN tmp_col TEXT",
    ],
)
def test_business_db_rejects_write_operations(business_db: Session, sql: str) -> None:
    """PostgreSQL permissions must reject all write and DDL operations on business_db."""
    with pytest.raises(ProgrammingError):
        business_db.execute(text(sql))
    business_db.rollback()


def test_app_db_write_functionality(app_db: Session, app_test_table: str) -> None:
    """Application DB supports INSERT, SELECT, UPDATE, and DELETE in app schema."""
    inserted_id = app_db.execute(
        text(f"INSERT INTO {app_test_table} (name) VALUES (:name) RETURNING id"),
        {"name": "initial_value"},
    ).scalar_one()
    app_db.commit()

    fetched = app_db.execute(
        text(f"SELECT name FROM {app_test_table} WHERE id = :id"),
        {"id": inserted_id},
    ).scalar_one()
    assert fetched == "initial_value"

    app_db.execute(
        text(f"UPDATE {app_test_table} SET name = :name WHERE id = :id"),
        {"name": "updated_value", "id": inserted_id},
    )
    app_db.commit()

    updated = app_db.execute(
        text(f"SELECT name FROM {app_test_table} WHERE id = :id"),
        {"id": inserted_id},
    ).scalar_one()
    assert updated == "updated_value"

    app_db.execute(
        text(f"DELETE FROM {app_test_table} WHERE id = :id"),
        {"id": inserted_id},
    )
    app_db.commit()

    remaining = app_db.execute(
        text(f"SELECT COUNT(*) FROM {app_test_table} WHERE id = :id"),
        {"id": inserted_id},
    ).scalar_one()
    assert remaining == 0

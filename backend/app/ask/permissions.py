from __future__ import annotations

from app.config import get_settings


def parse_role_table_permissions(raw: str | None) -> dict[str, frozenset[str]]:
    """Parse 'role:table1,table2;role2:table3' permissions into a normalized mapping."""
    if not raw or not raw.strip():
        return {}
    permissions: dict[str, set[str]] = {}
    for entry in raw.split(";"):
        entry = entry.strip()
        if not entry:
            continue
        role, separator, tables = entry.partition(":")
        if not separator:
            continue
        role_key = role.strip().lower()
        table_values = {table.strip().lower() for table in tables.split(",") if table.strip()}
        if not role_key or not table_values:
            continue
        permissions.setdefault(role_key, set()).update(table_values)
    return {role: frozenset(tables) for role, tables in permissions.items()}


def allowed_tables_for_role(role: str) -> list[str]:
    """Return the base allowed tables filtered by the caller's role permissions.

    When ASK_ROLE_ALLOWED_TABLES is unset, every configured allowed role may query
    the configured ASK_ALLOWED_TABLES. When configured, a role without an explicit
    entry is granted no tables.
    """
    settings = get_settings()
    base_tables = [
        str(table).strip() for table in settings.ASK_ALLOWED_TABLES if str(table).strip()
    ]
    permissions = parse_role_table_permissions(settings.ASK_ROLE_ALLOWED_TABLES)
    if not permissions:
        return base_tables
    role_key = role.strip().lower()
    if role_key not in permissions:
        return []
    permitted = permissions[role_key]
    return [table for table in base_tables if table.lower() in permitted]


__all__ = ["allowed_tables_for_role", "parse_role_table_permissions"]

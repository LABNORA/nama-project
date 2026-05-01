"""ترحيلات خفيفة لـ SQLite (بدون Alembic)."""

from __future__ import annotations

from sqlalchemy import inspect, text

from .extensions import db


def run_lightweight_migrations() -> None:
    try:
        if db.engine.dialect.name != "sqlite":
            return
        insp = inspect(db.engine)
        with db.engine.begin() as conn:
            if "transactions" in insp.get_table_names():
                cols = {c["name"] for c in insp.get_columns("transactions")}
                if "category" in cols:
                    conn.execute(text("ALTER TABLE transactions DROP COLUMN category"))
                if "customer_id" not in cols:
                    conn.execute(text("ALTER TABLE transactions ADD COLUMN customer_id INTEGER"))
    except Exception:
        pass

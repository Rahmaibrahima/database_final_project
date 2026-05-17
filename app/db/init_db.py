"""Initialize database: run schema.sql + create app_user table for auth.

Usage:  python -m app.db.init_db
"""
from pathlib import Path
from sqlalchemy import text

from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password
from app.db.session import engine

log = get_logger(__name__)

APP_USER_DDL = """
CREATE TABLE IF NOT EXISTS app_user (
    id              UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    username        VARCHAR(80)     NOT NULL UNIQUE,
    email           VARCHAR(180)    NOT NULL UNIQUE,
    full_name       VARCHAR(150),
    hashed_password VARCHAR(255)    NOT NULL,
    role            VARCHAR(20)     NOT NULL DEFAULT 'VIEWER'
                    CHECK (role IN ('ADMIN','PM','VIEWER')),
    branch_id       UUID            REFERENCES branch(id) ON DELETE SET NULL,
    is_active       BOOLEAN         NOT NULL DEFAULT TRUE,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_app_user_role   ON app_user(role);
CREATE INDEX IF NOT EXISTS idx_app_user_branch ON app_user(branch_id);
"""

SEED_ADMIN_SQL = """
INSERT INTO app_user (username, email, full_name, hashed_password, role)
VALUES (:username, :email, :full_name, :hashed_password, 'ADMIN')
ON CONFLICT (username) DO NOTHING;
"""


def init_database() -> None:
    """Run schema.sql (if not yet loaded) + create app_user + seed default admin."""
    schema_path = Path(__file__).parent / "schema.sql"
    if not schema_path.exists():
        raise FileNotFoundError(f"schema.sql not found at {schema_path}")

    with engine.begin() as conn:
        # Detect if schema is already loaded — check for a core table
        already_loaded = conn.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema='public' AND table_name='country'
                )
            """)
        ).scalar()

        if not already_loaded:
            schema_sql = schema_path.read_text()
            log.info("Running schema.sql (%d bytes)...", len(schema_sql))
            conn.execute(text(schema_sql))
            log.info("Schema loaded.")
        else:
            log.info("Schema already present — skipping schema.sql.")

        # Create auth table (depends on branch table existing first)
        conn.execute(text(APP_USER_DDL))
        log.info("app_user table ready.")

        # Seed default admin
        conn.execute(
            text(SEED_ADMIN_SQL),
            {
                "username": "admin",
                "email": "admin@trig.local",
                "full_name": "Default Administrator",
                "hashed_password": hash_password("admin"),
            },
        )
        log.info("Default admin user seeded (username=admin / password=admin).")

    log.info("Database initialization complete.")


if __name__ == "__main__":
    configure_logging()
    init_database()

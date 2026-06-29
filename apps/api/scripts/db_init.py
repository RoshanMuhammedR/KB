from __future__ import annotations

from psycopg import connect, sql
from sqlalchemy.engine import make_url

from app.config.settings import settings


def main() -> None:
    """Create the configured local database before migrations run."""
    url = make_url(settings.database_url)
    database_name = url.database
    if not database_name:
        raise RuntimeError("DATABASE_URL must include a database name")

    admin_url = url.set(drivername="postgresql", database="postgres")
    conninfo = admin_url.render_as_string(hide_password=False)

    with connect(conninfo, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database_name,))
            if cursor.fetchone() is not None:
                print(f"database {database_name} already exists")
                return

            cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
            print(f"created database {database_name}")


if __name__ == "__main__":
    main()


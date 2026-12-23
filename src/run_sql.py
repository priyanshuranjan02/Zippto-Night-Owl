from pathlib import Path

import duckdb


def main():
    project_root = Path(__file__).resolve().parents[1]

    database_path = (
        project_root / "data" / "processed" / "zippto_analytics.duckdb"
    )

    sql_path = project_root / "sql" / "01_clean_analytics.sql"

    if not database_path.is_file():
        raise FileNotFoundError(database_path)

    if not sql_path.is_file():
        raise FileNotFoundError(sql_path)

    connection = duckdb.connect(str(database_path))

    try:
        connection.execute("SET TimeZone = 'Asia/Kolkata'")

        connection.execute(
            sql_path.read_text(encoding="utf-8")
        )

        views = connection.execute("""
            SELECT table_name
            FROM information_schema.views
            WHERE table_schema = 'main'
              AND table_name LIKE 'v_%'
            ORDER BY table_name
        """).fetchdf()

        print("\nANALYTICS VIEWS CREATED")
        print(views.to_string(index=False))

        print(f"\nTotal views: {len(views)}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
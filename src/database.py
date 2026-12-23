from pathlib import Path

import duckdb

def build_database(project_root: Path) -> Path:
    project_root = Path(project_root).resolve()

    raw_dir = project_root / "data" / "raw"
    processed_dir = project_root / "data" / "processed"

    processed_dir.mkdir(parents=True, exist_ok=True)

    database_path = processed_dir / "zippto_analytics.duckdb"

    sources = {
        "orders_cleaned": processed_dir / "orders_cleaned.csv",
        "orders_delivered": processed_dir / "orders_delivered.csv",
        "refunds_linked": processed_dir / "refunds_linked.csv",
        "orders_cancelled": processed_dir / "orders_cancelled.csv",
        "stores": raw_dir / "stores.csv",
        "customers": raw_dir / "customers.csv",
        "riders": raw_dir / "riders.csv",
        "experiment_assignment": raw_dir / "experiment_assignment.csv",
        "cost_rider_by_hour": raw_dir / "cost_rider_by_hour.csv",
        "orders_raw": raw_dir / "orders.csv",
    }

    for table, path in sources.items():
        if not path.is_file():
            raise FileNotFoundError(
                f"Required source for {table} not found: {path}"
            )

    cost_sheet_path = raw_dir / "cost_sheet.json"

    if not cost_sheet_path.is_file():
        raise FileNotFoundError(
            f"Cost sheet not found: {cost_sheet_path}"
        )

    connection = duckdb.connect(str(database_path))

    try:
        connection.execute("SET TimeZone = 'Asia/Kolkata'")

        print("\nBUILDING ZIPPTO ANALYTICS DATABASE\n")

        for table, path in sources.items():
            escaped_path = path.as_posix().replace("'", "''")

            if table == "orders_raw":
                query = f"""
                    CREATE OR REPLACE TABLE {table} AS
                    SELECT *
                    FROM read_csv_auto(
                        '{escaped_path}',
                        header = true,
                        all_varchar = true
                    )
                """
            else:
                query = f"""
                    CREATE OR REPLACE TABLE {table} AS
                    SELECT *
                    FROM read_csv_auto(
                        '{escaped_path}',
                        header = true,
                        sample_size = -1
                    )
                """

            connection.execute(query)

            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"Loaded {table}: {count:,} rows")

        escaped_cost_path = (
            cost_sheet_path.as_posix().replace("'", "''")
        )

        connection.execute(
            f"""
            CREATE OR REPLACE TABLE cost_sheet AS
            SELECT *
            FROM read_json_auto('{escaped_cost_path}')
            """
        )

        print("Loaded cost_sheet")

        print("\nDATABASE SUMMARY")

        tables = list(sources.keys()) + ["cost_sheet"]

        for table in tables:
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count:,} rows")

        raw_columns = connection.execute(
            "DESCRIBE orders_raw"
        ).fetchdf()

        if not raw_columns["column_type"].eq("VARCHAR").all():
            raise RuntimeError(
                "orders_raw must contain only VARCHAR columns"
            )

        print("\nRAW TIMESTAMP VERIFICATION")

        utc_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM orders_raw
            WHERE ends_with(trim(created_at), 'Z')
            """
        ).fetchone()[0]

        print(f"Raw UTC timestamp rows: {utc_count:,}")

        if utc_count != 102224:
            raise RuntimeError(
                f"Unexpected UTC timestamp count: {utc_count}"
            )

        print("\nDatabase created and verified successfully.")

        return database_path

    finally:
        connection.close()


def main():
    project_root = Path(__file__).resolve().parents[1]

    database_path = build_database(project_root)

    print(f"\nDatabase location: {database_path}")


if __name__ == "__main__":
    main()
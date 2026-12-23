from pathlib import Path

import duckdb

def main():
    root = Path(__file__).resolve().parents[1]

    database_path = (
        root / "data" / "processed" / "zippto_analytics.duckdb"
    )

    sql_path = root / "sql" / "04_experiment_analysis.sql"

    if not database_path.is_file():
        raise FileNotFoundError(database_path)

    if not sql_path.is_file():
        raise FileNotFoundError(sql_path)

    con = duckdb.connect(str(database_path))

    try:
        con.execute("SET TimeZone = 'Asia/Kolkata'")

        con.execute(sql_path.read_text(encoding="utf-8"))

        views = [
            "v_experiment_night_order_economics",
            "v_experiment_user_metrics",
            "v_experiment_randomization_base",
            "v_experiment_user_week"
        ]

        print("\nEXPERIMENT VIEWS CREATED")

        for view in views:
            count = con.execute(
                f"SELECT COUNT(*) FROM {view}"
            ).fetchone()[0]

            print(f"{view}: {count:,} rows")

        print("\nEXPERIMENT GROUP SUMMARY")

        print(
            con.execute("""
                SELECT
                    experiment_group,
                    COUNT(*) AS assigned_users,
                    SUM(night_orders) AS night_orders,
                    ROUND(
                        AVG(night_orders), 4
                    ) AS orders_per_assigned_user,
                    ROUND(
                        AVG(night_converted::INTEGER) * 100, 2
                    ) AS conversion_pct
                FROM v_experiment_user_metrics
                GROUP BY experiment_group
                ORDER BY experiment_group
            """).fetchdf().to_string(index=False)
        )

        print("\nSQL experiment views created successfully.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
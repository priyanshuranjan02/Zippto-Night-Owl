from itertools import combinations
from pathlib import Path
import shutil

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data" / "processed" / "zippto_analytics.duckdb"
OUTPUT_DIR = ROOT / "dashboard" / "data"
EXPERIMENT_DIR = ROOT / "reports" / "experiment_analysis"

REPORT_FILES = {
    "experiment_effect_estimates.csv": "effect_estimates.csv",
    "weekly_experiment_effects.csv": "weekly_effects.csv",
}


def export_dashboard_data():
    if not DB_PATH.is_file():
        raise FileNotFoundError(
            f"Analytics database not found: {DB_PATH}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(DB_PATH), read_only=True)

    try:
        cities = con.execute("""
            SELECT DISTINCT city
            FROM v_delivered_orders_since_launch
            ORDER BY city
        """).fetchdf()["city"].tolist()

        # Operational metrics: city × day/night.
        operational = con.execute("""
            SELECT
                city,
                hour_band,
                COUNT(*) AS order_count,
                SUM(gmv) AS gross_gmv,
                AVG(gmv) AS average_order_value,
                SUM(net_gmv) AS net_gmv,
                -SUM(refund_gmv) AS refunded_gmv,
                SUM(
                    CASE WHEN is_on_time THEN 1 ELSE 0 END
                ) AS on_time_orders,
                100.0 * SUM(
                    CASE WHEN is_on_time THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(*), 0) AS on_time_pct,
                100.0 * (-SUM(refund_gmv))
                    / NULLIF(SUM(gmv), 0) AS refund_rate_pct
            FROM v_delivered_orders_since_launch_with_refunds
            GROUP BY city, hour_band
            ORDER BY city, hour_band
        """).fetchdf()

        # City-level unit economics: already aggregated in SQL.
        economics = con.execute("""
            SELECT
                city,
                hour_band,
                order_count,
                net_revenue,
                total_rider_cost,
                total_packaging_cost,
                night_store_cost,
                total_contribution_margin
            FROM v_city_hour_band_economics
            ORDER BY city, hour_band
        """).fetchdf()

        economics["cm_per_order"] = (
            economics["total_contribution_margin"]
            / economics["order_count"]
        )

        # Exact repeat-rate aggregates for all 15 possible city scopes.
        repeat_rows = []

        for size in range(1, len(cities) + 1):
            for selected in combinations(cities, size):
                placeholders = ", ".join(["?"] * len(selected))

                result = con.execute(
                    f"""
                    WITH customer_night_orders AS (
                        SELECT
                            customer_id,
                            COUNT(*) AS night_order_count
                        FROM v_delivered_orders_since_launch
                        WHERE hour_band = 'night'
                          AND city IN ({placeholders})
                        GROUP BY customer_id
                    )
                    SELECT
                        COUNT(*) AS customers_with_night_orders,
                        COUNT(*) FILTER (
                            WHERE night_order_count >= 2
                        ) AS repeat_night_customers,
                        100.0 * COUNT(*) FILTER (
                            WHERE night_order_count >= 2
                        ) / NULLIF(COUNT(*), 0) AS repeat_rate_pct
                    FROM customer_night_orders
                    """,
                    list(selected),
                ).fetchdf().iloc[0].to_dict()

                repeat_rows.append({
                    "city_scope": "|".join(selected),
                    **result,
                })

        repeat_metrics = pd.DataFrame(repeat_rows)

        # All-period delivered order count.
        overview = con.execute("""
            SELECT COUNT(*) AS all_period_delivered_orders
            FROM v_delivered_orders
        """).fetchdf()

        # Experiment results: one row per assigned group.
        experiment = con.execute("""
            SELECT
                u.experiment_group,
                COUNT(*) AS assigned_users,
                SUM(u.night_orders) AS night_orders,
                SUM(u.night_orders) * 1.0
                    / COUNT(*) AS orders_per_assigned_user,
                AVG(
                    CASE WHEN u.night_converted
                         THEN 1.0 ELSE 0.0 END
                ) * 100 AS conversion_pct,
                SUM(u.night_gmv)
                    / NULLIF(SUM(u.night_orders), 0) AS night_aov,
                AVG(m.variable_contribution_margin)
                    AS variable_cm_per_assigned_user,
                AVG(m.fully_loaded_contribution_margin)
                    AS fully_loaded_cm_per_assigned_user,
                AVG(m.allocated_store_cost)
                    AS allocated_store_cost_per_assigned_user
            FROM v_experiment_user_metrics u
            JOIN v_experiment_user_margin_components m
                ON u.customer_id = m.customer_id
               AND u.experiment_group = m.experiment_group
            GROUP BY u.experiment_group
            ORDER BY u.experiment_group
        """).fetchdf()

        # Weekly experiment results: one row per week and group.
        weekly = con.execute("""
            SELECT
                week_index,
                experiment_group,
                AVG(night_orders) AS orders_per_assigned_user
            FROM v_experiment_user_week
            GROUP BY week_index, experiment_group
            ORDER BY week_index, experiment_group
        """).fetchdf()

        # Only aggregated statistical reports are copied.
        for destination_name, source_name in REPORT_FILES.items():
            source = EXPERIMENT_DIR / source_name

            if not source.is_file():
                raise FileNotFoundError(
                    f"Required experiment report not found: {source}"
                )

            shutil.copy2(
                source,
                OUTPUT_DIR / destination_name,
            )

        exports = {
            "operational_metrics.csv": operational,
            "city_economics.csv": economics,
            "repeat_metrics_by_city_scope.csv": repeat_metrics,
            "overview.csv": overview,
            "experiment_summary.csv": experiment,
            "weekly_experiment_summary.csv": weekly,
        }

        # Safety check: no row-level customer/order identifiers.
        prohibited_columns = {
            "customer_id",
            "order_id",
            "store_id",
            "rider_id",
            "assigned_at",
        }

        for filename, frame in exports.items():
            exposed = prohibited_columns.intersection(frame.columns)

            if exposed:
                raise ValueError(
                    f"Sensitive columns in {filename}: {sorted(exposed)}"
                )

            output_path = OUTPUT_DIR / filename
            frame.to_csv(output_path, index=False)

            print(
                f"Exported {filename}: "
                f"{len(frame):,} aggregate rows"
            )

        print("\nDASHBOARD DATA EXPORT COMPLETED")
        print(f"Output directory: {OUTPUT_DIR}")
        print("No customer, order, store or rider identifiers exported.")

    finally:
        con.close()


if __name__ == "__main__":
    export_dashboard_data()
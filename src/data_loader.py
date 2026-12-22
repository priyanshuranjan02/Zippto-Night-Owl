import json
from pathlib import Path

import pandas as pd


EXPECTED_COLUMNS = {
    "orders": {
        "order_id", "customer_id", "store_id", "rider_id",
        "city", "created_at", "source_system", "status",
        "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes", "is_test"
    },
    "customers": {
        "customer_id", "city", "signup_date"
    },
    "stores": {
        "store_id", "city", "night_enabled"
    },
    "riders": {
        "rider_id", "city"
    },
    "experiment_assignment": {
        "customer_id", "experiment_group", "assigned_at"
    },
    "cost_rider_by_hour": {
        "hour", "rider_cost_per_order"
    }
}

CSV_FILES = {
    name: f"{name}.csv"
    for name in EXPECTED_COLUMNS
}


def load_raw_data(data_dir):
    data_dir = Path(data_dir)

    if not data_dir.exists():
        raise FileNotFoundError(
            f"Data directory not found: {data_dir}"
        )

    datasets = {}

    for name, filename in CSV_FILES.items():
        file_path = data_dir / filename

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required dataset missing: {file_path}"
            )

        df = pd.read_csv(file_path, low_memory=False)

        missing_columns = EXPECTED_COLUMNS[name] - set(df.columns)

        if missing_columns:
            raise ValueError(
                f"{filename} is missing columns: "
                f"{sorted(missing_columns)}"
            )

        datasets[name] = df

    cost_path = data_dir / "cost_sheet.json"

    if not cost_path.is_file():
        raise FileNotFoundError(
            f"Cost sheet missing: {cost_path}"
        )

    with cost_path.open("r", encoding="utf-8") as file:
        datasets["cost_sheet"] = json.load(file)

    return datasets


def get_dataset_summary(datasets):
    summary = []

    for name, data in datasets.items():
        if isinstance(data, pd.DataFrame):
            summary.append({
                "dataset": name,
                "rows": len(data),
                "columns": len(data.columns),
                "missing_values": int(data.isna().sum().sum())
            })

    return pd.DataFrame(summary)
import json
from pathlib import Path

from src.data_loader import load_raw_data
from src.data_cleaning import clean_orders
from src.data_validation import validate_cleaning_result


def main():
    project_root = Path(__file__).resolve().parents[1]
    raw_dir = project_root / "data" / "raw"
    output_dir = project_root / "data" / "processed"

    output_dir.mkdir(parents=True, exist_ok=True)

    datasets = load_raw_data(raw_dir)

    cleaned = clean_orders(
        datasets["orders"],
        datasets["stores"]
    )

    validation = validate_cleaning_result(
        datasets["orders"],
        cleaned
    )

    print("\nDATA QUALITY VALIDATION")
    print(validation.to_string(index=False))

    if not validation["passed"].all():
        raise RuntimeError("Data quality validation failed. Outputs not exported.")

    exports = {
        "orders_cleaned.csv": cleaned["business_orders"],
        "orders_delivered.csv": cleaned["delivered_orders"],
        "refunds_linked.csv": cleaned["refunds"],
        "orders_cancelled.csv": cleaned["cancelled_orders"],
        "test_orders_excluded.csv": cleaned["test_orders"],
        "duplicate_rows_removed.csv": cleaned["duplicate_rows_removed"]
    }

    for filename, dataframe in exports.items():
        dataframe.to_csv(
            output_dir / filename,
            index=False
        )
        print(f"Exported: {filename} ({len(dataframe):,} rows)")

    validation.to_csv(
        output_dir / "validation_results.csv",
        index=False
    )

    audit = {
        **cleaned["audit"],
        "validation_checks": int(len(validation)),
        "validation_passed": int(validation["passed"].sum()),
        "validation_failed": int((~validation["passed"]).sum()),
        "pipeline_status": "PASSED"
    }

    with (output_dir / "data_quality_audit.json").open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(audit, file, indent=4)

    print("\nAUDIT SUMMARY")
    print(json.dumps(audit, indent=4))
    print("\nData quality pipeline completed successfully.")


if __name__ == "__main__":
    main()
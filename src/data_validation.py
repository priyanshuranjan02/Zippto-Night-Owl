import pandas as pd


def validate_cleaning_result(raw_orders, cleaned):
    deduplicated = cleaned["deduplicated_orders"]
    test_orders = cleaned["test_orders"]
    business_orders = cleaned["business_orders"]
    delivered = cleaned["delivered_orders"]
    refunds = cleaned["refunds"]
    cancelled = cleaned["cancelled_orders"]
    duplicates = cleaned["duplicate_rows_removed"]
    audit = cleaned["audit"]

    checks = []

    def add_check(name, passed, details):
        checks.append({
            "check": name,
            "passed": bool(passed),
            "details": details
        })

    add_check(
        "Raw row reconciliation",
        len(raw_orders) == len(deduplicated) + len(duplicates),
        f"{len(raw_orders)} = {len(deduplicated)} + {len(duplicates)}"
    )

    add_check(
        "Unique order IDs",
        deduplicated["order_id"].is_unique,
        f"{deduplicated['order_id'].nunique()} unique IDs"
    )

    add_check(
        "Duplicate count",
        len(duplicates) == audit["duplicate_rows_removed"],
        f"{len(duplicates)} duplicate rows removed"
    )

    add_check(
        "Test/business partition",
        len(test_orders) + len(business_orders) == len(deduplicated),
        f"{len(test_orders)} test + {len(business_orders)} business"
    )

    add_check(
        "No test orders in business data",
        not business_orders["is_test"].any(),
        f"{int(business_orders['is_test'].sum())} test records remain"
    )

    add_check(
        "Business status reconciliation",
        len(business_orders) == len(delivered) + len(refunds) + len(cancelled),
        f"{len(business_orders)} = {len(delivered)} + "
        f"{len(refunds)} + {len(cancelled)}"
    )

    add_check(
        "Delivered orders have unique IDs",
        delivered["order_id"].is_unique,
        f"{len(delivered)} delivered orders"
    )

    add_check(
        "Refund GMV is negative",
        refunds["gmv"].lt(0).all(),
        f"{len(refunds)} refund records checked"
    )

    add_check(
        "All refunds linked",
        refunds["original_order_id"].notna().all()
        and refunds["original_created_at_ist"].notna().all(),
        f"{refunds['original_order_id'].notna().sum()} linked refunds"
    )

    add_check(
        "Timestamps converted to IST",
        str(deduplicated["created_at_ist"].dt.tz) == "Asia/Kolkata"
        and deduplicated["created_at_ist"].notna().all(),
        f"Timezone: {deduplicated['created_at_ist'].dt.tz}"
    )

    add_check(
        "Canonical cities available",
        deduplicated["city"].notna().all(),
        f"{deduplicated['city'].nunique()} canonical cities"
    )

    add_check(
        "Delivered status consistency",
        delivered["status"].eq("DELIVERED").all(),
        "All delivered records have DELIVERED status"
    )

    report = pd.DataFrame(checks)

    return report
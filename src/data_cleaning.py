import pandas as pd

TIMEZONE = "Asia/Kolkata"
VALID_STATUSES = {"DELIVERED", "REFUNDED", "CANCELLED"}


def clean_orders(orders: pd.DataFrame, stores: pd.DataFrame) -> dict:
    required_orders = {
        "order_id", "customer_id", "store_id", "rider_id",
        "city", "created_at", "source_system", "status",
        "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes", "is_test"
    }

    required_stores = {"store_id", "city", "night_enabled"}

    missing = required_orders - set(orders.columns)
    if missing:
        raise ValueError(f"Orders missing columns: {sorted(missing)}")

    missing = required_stores - set(stores.columns)
    if missing:
        raise ValueError(f"Stores missing columns: {sorted(missing)}")

    out = orders.rename(
        columns={
            "city": "city_raw",
            "created_at": "created_at_raw"
        }
    ).copy()

    source = out["source_system"].astype("string")
    app_mask = source.eq("app")
    legacy_mask = source.eq("legacy_pos")

    if (~(app_mask | legacy_mask)).any():
        raise ValueError("Unexpected source_system values found")

    raw_ts = out["created_at_raw"].astype("string")
    utc_marker = raw_ts.str.endswith("Z", na=False)

    if (legacy_mask & ~utc_marker).any() or (app_mask & utc_marker).any():
        raise ValueError("Timestamp format does not match source_system")

    created_at_ist = pd.Series(
        pd.NaT,
        index=out.index,
        dtype=f"datetime64[ns, {TIMEZONE}]"
    )

    app_ts = pd.to_datetime(
        out.loc[app_mask, "created_at_raw"],
        errors="coerce"
    )

    legacy_ts = pd.to_datetime(
        out.loc[legacy_mask, "created_at_raw"],
        errors="coerce",
        utc=True
    )

    if app_ts.isna().any() or legacy_ts.isna().any():
        raise ValueError("Unparseable created_at values found")

    created_at_ist.loc[app_mask] = app_ts.dt.tz_localize(TIMEZONE)
    created_at_ist.loc[legacy_mask] = legacy_ts.dt.tz_convert(TIMEZONE)

    out["created_at_ist"] = created_at_ist

    store_map = stores.set_index("store_id")["city"]

    if not store_map.index.is_unique:
        raise ValueError("stores.store_id must be unique")

    out["city"] = out["store_id"].map(store_map)

    if out["city"].isna().any():
        raise ValueError("Orders contain unknown store IDs")

    city_corrections = int(out["city_raw"].ne(out["city"]).sum())

    unexpected_statuses = (
        set(out["status"].dropna().unique()) - VALID_STATUSES
    )

    if unexpected_statuses:
        raise ValueError(
            f"Unexpected order statuses: {sorted(unexpected_statuses)}"
        )

    duplicate_mask = out.duplicated("order_id", keep=False)

    comparable_columns = [
        column for column in out.columns
        if column not in {
            "city_raw",
            "created_at_raw",
            "source_system"
        }
    ]

    duplicate_variation = (
        out.loc[duplicate_mask]
        .groupby("order_id")[comparable_columns]
        .nunique(dropna=False)
        .gt(1)
    )

    conflict_ids = duplicate_variation.index[
        duplicate_variation.any(axis=1)
    ].tolist()

    if conflict_ids:
        raise ValueError(
            f"Conflicting duplicate order IDs: {conflict_ids[:10]}"
        )

    duplicate_rows_removed = out.loc[
        out.duplicated("order_id", keep="first")
    ].copy()

    deduplicated = out.drop_duplicates(
        "order_id",
        keep="first"
    ).copy()

    deduplicated["is_test"] = (
        deduplicated["is_test"].fillna(False).astype(bool)
    )

    test_orders = deduplicated.loc[
        deduplicated["is_test"]
    ].copy()

    business_orders = deduplicated.loc[
        ~deduplicated["is_test"]
    ].copy()

    delivered_orders = business_orders.loc[
        business_orders["status"].eq("DELIVERED")
    ].copy()

    refunds = business_orders.loc[
        business_orders["status"].eq("REFUNDED")
    ].copy()

    cancelled_orders = business_orders.loc[
        business_orders["status"].eq("CANCELLED")
    ].copy()

    if (refunds["gmv"] >= 0).any():
        raise ValueError("Refund rows must have negative GMV")

    refunds["original_order_id"] = refunds["order_id"].str.replace(
        r"-R$", "", regex=True
    )

    original_lookup = delivered_orders[
        ["order_id", "customer_id", "store_id", "city", "created_at_ist"]
    ].rename(
        columns={
            "order_id": "original_order_id",
            "customer_id": "original_customer_id",
            "store_id": "original_store_id",
            "city": "original_city",
            "created_at_ist": "original_created_at_ist"
        }
    )

    refunds_linked = refunds.merge(
        original_lookup,
        on="original_order_id",
        how="left",
        validate="one_to_one",
        indicator=True
    )

    if not refunds_linked["_merge"].eq("both").all():
        missing_ids = refunds_linked.loc[
            refunds_linked["_merge"].ne("both"),
            "order_id"
        ].head(10).tolist()

        raise ValueError(
            f"Refunds without delivered original orders: {missing_ids}"
        )

    refunds_linked = refunds_linked.drop(columns="_merge")

    audit = {
        "raw_rows": int(len(orders)),
        "raw_unique_order_ids": int(orders["order_id"].nunique()),
        "duplicate_rows_removed": int(len(duplicate_rows_removed)),
        "duplicate_order_ids": int(
            duplicate_rows_removed["order_id"].nunique()
        ),
        "raw_utc_timestamp_rows": int(utc_marker.sum()),
        "city_rows_corrected": city_corrections,
        "raw_test_order_rows": int(orders["is_test"].sum()),
        "unique_test_orders_excluded": int(len(test_orders)),
        "delivered_test_orders_excluded": int(
            test_orders["status"].eq("DELIVERED").sum()
        ),
        "cleaned_delivered_orders": int(len(delivered_orders)),
        "cleaned_refund_rows": int(len(refunds)),
        "cleaned_cancelled_orders": int(len(cancelled_orders)),
        "refunds_linked_to_delivered_orders": int(len(refunds_linked))
    }

    return {
        "deduplicated_orders": deduplicated,
        "test_orders": test_orders,
        "business_orders": business_orders,
        "delivered_orders": delivered_orders,
        "refunds": refunds_linked,
        "cancelled_orders": cancelled_orders,
        "duplicate_rows_removed": duplicate_rows_removed,
        "audit": audit
    }
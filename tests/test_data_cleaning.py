import pandas as pd
import pytest

from src.data_cleaning import clean_orders


def make_order(
    order_id,
    created_at="2026-10-01 01:00:00",
    source_system="app",
    status="DELIVERED",
    gmv=100,
    is_test=False,
    city="Delhi",
    store_id="s1"
):
    return {
        "order_id": order_id,
        "customer_id": "c1",
        "store_id": store_id,
        "rider_id": "r1",
        "city": city,
        "created_at": created_at,
        "source_system": source_system,
        "status": status,
        "gmv": gmv,
        "discount": 0,
        "delivery_fee": 0,
        "promo_code": None,
        "promised_minutes": 10,
        "delivered_minutes": 8 if status == "DELIVERED" else None,
        "is_test": is_test
    }


@pytest.fixture
def stores():
    return pd.DataFrame([
        {"store_id": "s1", "city": "Delhi", "night_enabled": True}
    ])


def test_duplicate_removal_after_timestamp_normalization(stores):
    orders = pd.DataFrame([
        make_order("o1", city="delhi"),
        make_order(
            "o1",
            created_at="2026-09-30T19:30:00Z",
            source_system="legacy_pos"
        )
    ])

    result = clean_orders(orders, stores)

    assert result["audit"]["duplicate_rows_removed"] == 1
    assert len(result["delivered_orders"]) == 1


def test_timezone_conversion(stores):
    orders = pd.DataFrame([
        make_order("o1"),
        make_order(
            "o2",
            created_at="2026-09-30T19:30:00Z",
            source_system="legacy_pos"
        )
    ])

    result = clean_orders(orders, stores)

    timestamps = result["delivered_orders"]["created_at_ist"]

    assert str(timestamps.dt.tz) == "Asia/Kolkata"
    assert timestamps.nunique() == 1


def test_test_orders_excluded(stores):
    orders = pd.DataFrame([
        make_order("o1"),
        make_order("t1", is_test=True)
    ])

    result = clean_orders(orders, stores)

    assert len(result["delivered_orders"]) == 1
    assert len(result["test_orders"]) == 1
    assert not result["business_orders"]["is_test"].any()


def test_refund_preserved_and_linked(stores):
    orders = pd.DataFrame([
        make_order("o1"),
        make_order(
            "o1-R",
            created_at="2026-10-02 02:00:00",
            status="REFUNDED",
            gmv=-100
        )
    ])

    result = clean_orders(orders, stores)

    refunds = result["refunds"]

    assert len(refunds) == 1
    assert refunds.iloc[0]["gmv"] == -100
    assert refunds.iloc[0]["original_order_id"] == "o1"
    assert pd.notna(refunds.iloc[0]["original_created_at_ist"])


def test_conflicting_duplicates_are_rejected(stores):
    orders = pd.DataFrame([
        make_order("o1", gmv=100),
        make_order("o1", gmv=200)
    ])

    with pytest.raises(ValueError, match="Conflicting duplicate"):
        clean_orders(orders, stores)


def test_unknown_store_is_rejected(stores):
    orders = pd.DataFrame([
        make_order("o1", store_id="unknown")
    ])

    with pytest.raises(ValueError, match="unknown store IDs"):
        clean_orders(orders, stores)


def test_invalid_utc_timestamp_format_is_rejected(stores):
    orders = pd.DataFrame([
        make_order(
            "o1",
            created_at="2026-10-01 01:00:00",
            source_system="legacy_pos"
        )
    ])

    with pytest.raises(ValueError, match="Timestamp format"):
        clean_orders(orders, stores)


def test_city_normalization_uses_store_reference(stores):
    orders = pd.DataFrame([
        make_order("o1", city="delhi"),
        make_order("o2", city="DELHI")
    ])

    result = clean_orders(orders, stores)

    delivered = result["delivered_orders"]

    assert delivered["city"].eq("Delhi").all()
    assert result["audit"]["city_rows_corrected"] == 2


def test_legitimate_null_values_are_preserved(stores):
    orders = pd.DataFrame([
        make_order("o1"),
        make_order("o2", status="CANCELLED")
    ])

    result = clean_orders(orders, stores)

    delivered = result["delivered_orders"]
    cancelled = result["cancelled_orders"]

    assert pd.isna(delivered.iloc[0]["promo_code"])
    assert pd.isna(cancelled.iloc[0]["promo_code"])
    assert pd.isna(cancelled.iloc[0]["delivered_minutes"])
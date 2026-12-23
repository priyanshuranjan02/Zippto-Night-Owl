SET TimeZone = 'Asia/Kolkata';

-- ============================================================
-- 1. Delivered orders with standardized analytical dimensions
-- ============================================================

CREATE OR REPLACE VIEW v_delivered_orders AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    created_at_ist AS order_ts_ist,
    CAST(created_at_ist AS DATE) AS order_date_ist,
    CAST(EXTRACT(HOUR FROM created_at_ist) AS INTEGER) AS order_hour_ist,
    gmv,
    discount,
    delivery_fee,
    promised_minutes,
    delivered_minutes,
    CASE
        WHEN EXTRACT(HOUR FROM created_at_ist) >= 0
         AND EXTRACT(HOUR FROM created_at_ist) < 4
        THEN 'night'
        ELSE 'day'
    END AS hour_band,
    CASE
        WHEN delivered_minutes <= promised_minutes THEN TRUE
        ELSE FALSE
    END AS is_on_time
FROM orders_delivered
WHERE status = 'DELIVERED'
  AND COALESCE(is_test, FALSE) = FALSE;


-- ============================================================
-- 2. Delivered orders since launch
-- ============================================================

CREATE OR REPLACE VIEW v_delivered_orders_since_launch AS
SELECT *
FROM v_delivered_orders
WHERE order_ts_ist >= TIMESTAMPTZ '2026-09-28 00:00:00+05:30';


-- ============================================================
-- 3. Refunds aggregated against original delivered orders
-- ============================================================

CREATE OR REPLACE VIEW v_refunds_by_original_order AS
SELECT
    original_order_id AS order_id,
    COUNT(*) AS refund_count,
    SUM(gmv) AS refund_gmv
FROM refunds_linked
GROUP BY original_order_id;


-- ============================================================
-- 4. Delivered orders with refund adjustments
-- ============================================================

CREATE OR REPLACE VIEW v_delivered_orders_with_refunds AS
SELECT
    o.*,
    COALESCE(r.refund_count, 0) AS refund_count,
    COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
    o.gmv + COALESCE(r.refund_gmv, 0.0) AS net_gmv
FROM v_delivered_orders o
LEFT JOIN v_refunds_by_original_order r
    ON o.order_id = r.order_id;


-- ============================================================
-- 5. Since-launch delivered orders with refunds
-- ============================================================

CREATE OR REPLACE VIEW v_delivered_orders_since_launch_with_refunds AS
SELECT *
FROM v_delivered_orders_with_refunds
WHERE order_ts_ist >= TIMESTAMPTZ '2026-09-28 00:00:00+05:30';


-- ============================================================
-- 6. Complete night-enabled store-night calendar
-- ============================================================

CREATE OR REPLACE VIEW v_night_store_calendar AS
WITH date_bounds AS (
    SELECT MAX(order_date_ist) AS last_order_date
    FROM v_delivered_orders_since_launch
)
SELECT
    CAST(calendar.night_timestamp AS DATE) AS night_date,
    s.store_id,
    s.city
FROM date_bounds b
CROSS JOIN generate_series(
    DATE '2026-09-28',
    b.last_order_date,
    INTERVAL '1 day'
) AS calendar(night_timestamp)
CROSS JOIN stores s
WHERE s.night_enabled = TRUE;


-- ============================================================
-- 7. Night order counts, including zero-order store-nights
-- ============================================================

CREATE OR REPLACE VIEW v_store_night_order_counts AS
SELECT
    c.night_date,
    c.store_id,
    c.city,
    COUNT(o.order_id) AS night_order_count
FROM v_night_store_calendar c
LEFT JOIN v_delivered_orders_since_launch o
    ON c.store_id = o.store_id
   AND c.night_date = o.order_date_ist
   AND o.hour_band = 'night'
GROUP BY
    c.night_date,
    c.store_id,
    c.city;


-- ============================================================
-- 8. Night store costs by city
-- ============================================================

CREATE OR REPLACE VIEW v_night_store_cost_by_city AS
SELECT
    n.city,
    COUNT(*) AS store_night_count,
    SUM(c.night_store_cost_per_store_per_night_inr)
        AS total_night_store_cost,
    SUM(n.night_order_count) AS total_night_orders,
    SUM(
        CASE
            WHEN n.night_order_count = 0
            THEN c.night_store_cost_per_store_per_night_inr
            ELSE 0
        END
    ) AS idle_store_night_cost
FROM v_store_night_order_counts n
CROSS JOIN cost_sheet c
GROUP BY n.city;


-- ============================================================
-- 9. Raw data quality counts for Q10 and Q11
-- ============================================================

CREATE OR REPLACE VIEW v_raw_data_quality_counts AS
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id)
        AS duplicate_rows,
    COUNT(*) FILTER (
        WHERE ends_with(trim(created_at), 'Z')
    ) AS utc_timestamp_rows
FROM orders_raw;
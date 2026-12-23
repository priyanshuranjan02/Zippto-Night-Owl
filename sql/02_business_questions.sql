SET TimeZone = 'Asia/Kolkata';

-- ============================================================
-- ORDER-LEVEL ECONOMICS
-- ============================================================

CREATE OR REPLACE VIEW v_order_economics_since_launch AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.city,
    o.order_ts_ist,
    o.order_date_ist,
    o.order_hour_ist,
    o.hour_band,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.refund_gmv,
    o.net_gmv,
    cs.gross_margin_on_goods
        * (o.net_gmv - o.discount)
        + o.delivery_fee AS net_revenue,
    rc.rider_cost_per_order AS rider_cost,
    cs.packaging_cost_per_order AS packaging_cost
FROM v_delivered_orders_since_launch_with_refunds o
JOIN cost_rider_by_hour rc
    ON o.order_hour_ist = rc.hour
CROSS JOIN cost_sheet cs;


-- ============================================================
-- CONTRIBUTION MARGIN BY CITY AND HOUR BAND
-- ============================================================

CREATE OR REPLACE VIEW v_city_hour_band_economics AS
WITH order_totals AS (
    SELECT
        city,
        hour_band,
        COUNT(*) AS order_count,
        SUM(gmv) AS gross_gmv,
        SUM(net_gmv) AS net_gmv,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM v_order_economics_since_launch
    GROUP BY city, hour_band
),
city_costs AS (
    SELECT
        city,
        total_night_store_cost
    FROM v_night_store_cost_by_city
)
SELECT
    o.*,
    CASE
        WHEN o.hour_band = 'night'
        THEN COALESCE(c.total_night_store_cost, 0)
        ELSE 0
    END AS night_store_cost,
    o.net_revenue
        - o.total_rider_cost
        - o.total_packaging_cost
        - CASE
            WHEN o.hour_band = 'night'
            THEN COALESCE(c.total_night_store_cost, 0)
            ELSE 0
          END AS total_contribution_margin
FROM order_totals o
LEFT JOIN city_costs c
    ON o.city = c.city;


-- ============================================================
-- Q1: CLEANED DELIVERED ORDERS (ALL 16 WEEKS)
-- ============================================================

CREATE OR REPLACE VIEW v_q01_answer AS
SELECT
    COUNT(*) AS cleaned_delivered_orders
FROM v_delivered_orders;


-- ============================================================
-- Q2: NET GMV BY CITY SINCE LAUNCH
-- ============================================================

CREATE OR REPLACE VIEW v_q02_answer AS
SELECT
    city,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (
        ORDER BY SUM(net_gmv) DESC
    ) AS city_rank
FROM v_delivered_orders_since_launch_with_refunds
GROUP BY city;


-- ============================================================
-- Q3: NIGHT ORDER SHARE
-- ============================================================

CREATE OR REPLACE VIEW v_q03_answer AS
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE hour_band = 'night'
    ) AS night_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE hour_band = 'night'
        ) / COUNT(*),
        2
    ) AS night_order_share_pct
FROM v_delivered_orders_since_launch;


-- ============================================================
-- Q4: AVERAGE ORDER VALUE BY NIGHT/DAY
-- ============================================================

CREATE OR REPLACE VIEW v_q04_answer AS
SELECT
    hour_band,
    COUNT(*) AS order_count,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM v_delivered_orders_since_launch
GROUP BY hour_band;


-- ============================================================
-- Q5: ON-TIME DELIVERY PERCENTAGE
-- ============================================================

CREATE OR REPLACE VIEW v_q05_answer AS
SELECT
    hour_band,
    COUNT(*) AS order_count,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END)
        AS on_time_orders,
    ROUND(
        100.0 * SUM(
            CASE WHEN is_on_time THEN 1 ELSE 0 END
        ) / COUNT(*),
        2
    ) AS on_time_pct
FROM v_delivered_orders_since_launch
GROUP BY hour_band;


-- ============================================================
-- Q6: CONTRIBUTION MARGIN PER ORDER
-- ============================================================

CREATE OR REPLACE VIEW v_q06_answer AS
WITH band_totals AS (
    SELECT
        hour_band,
        SUM(order_count) AS order_count,
        SUM(net_revenue) AS net_revenue,
        SUM(total_rider_cost) AS rider_cost,
        SUM(total_packaging_cost) AS packaging_cost,
        SUM(night_store_cost) AS night_store_cost,
        SUM(total_contribution_margin)
            AS total_contribution_margin
    FROM v_city_hour_band_economics
    GROUP BY hour_band
)
SELECT
    hour_band,
    order_count,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(rider_cost, 2) AS rider_cost,
    ROUND(packaging_cost, 2) AS packaging_cost,
    ROUND(night_store_cost, 2) AS night_store_cost,
    ROUND(total_contribution_margin, 2)
        AS total_contribution_margin,
    ROUND(
        total_contribution_margin / order_count,
        2
    ) AS contribution_margin_per_order
FROM band_totals;


-- ============================================================
-- Q7: CITY WITH MOST NEGATIVE NIGHT CM PER ORDER
-- ============================================================

CREATE OR REPLACE VIEW v_q07_answer AS
SELECT
    city,
    order_count AS night_orders,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(total_rider_cost, 2) AS rider_cost,
    ROUND(total_packaging_cost, 2) AS packaging_cost,
    ROUND(night_store_cost, 2) AS night_store_cost,
    ROUND(total_contribution_margin, 2)
        AS total_contribution_margin,
    ROUND(
        total_contribution_margin / order_count,
        2
    ) AS contribution_margin_per_night_order
FROM v_city_hour_band_economics
WHERE hour_band = 'night'
ORDER BY contribution_margin_per_night_order ASC;


-- ============================================================
-- Q8: NIGHT REPEAT RATE
-- ============================================================

CREATE OR REPLACE VIEW v_q08_answer AS
WITH customer_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM v_delivered_orders_since_launch
    WHERE hour_band = 'night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_night_orders,
    COUNT(*) FILTER (
        WHERE night_order_count >= 2
    ) AS repeat_night_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE night_order_count >= 2
        ) / COUNT(*),
        2
    ) AS night_repeat_rate_pct
FROM customer_night_orders;


-- ============================================================
-- Q9: REFUND RATE BY NIGHT/DAY
-- ============================================================

CREATE OR REPLACE VIEW v_q09_answer AS
SELECT
    hour_band,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(-SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(
        100.0 * (-SUM(refund_gmv)) / SUM(gmv),
        2
    ) AS refund_rate_pct
FROM v_delivered_orders_since_launch_with_refunds
GROUP BY hour_band;


-- ============================================================
-- Q10: DUPLICATE ORDER ROWS REMOVED
-- ============================================================

CREATE OR REPLACE VIEW v_q10_answer AS
SELECT
    duplicate_rows AS duplicate_order_rows_removed
FROM v_raw_data_quality_counts;


-- ============================================================
-- Q11: RAW UTC TIMESTAMP ROWS
-- ============================================================

CREATE OR REPLACE VIEW v_q11_answer AS
SELECT
    utc_timestamp_rows AS raw_utc_timestamp_rows
FROM v_raw_data_quality_counts;


-- ============================================================
-- Q12: FREE DELIVERY VS CONTROL
-- ============================================================

CREATE OR REPLACE VIEW v_q12_answer AS
WITH assigned_users AS (
    SELECT
        customer_id,
        MIN(experiment_group) AS experiment_group
    FROM experiment_assignment
    GROUP BY customer_id
    HAVING COUNT(DISTINCT experiment_group) = 1
),
night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM v_delivered_orders_since_launch
    WHERE hour_band = 'night'
    GROUP BY customer_id
),
group_metrics AS (
    SELECT
        a.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(COALESCE(n.night_order_count, 0))
            AS night_orders,
        SUM(COALESCE(n.night_order_count, 0)) * 1.0
            / COUNT(*) AS night_orders_per_assigned_user
    FROM assigned_users a
    LEFT JOIN night_orders n
        ON a.customer_id = n.customer_id
    GROUP BY a.experiment_group
),
group_rates AS (
    SELECT
        MAX(
            CASE WHEN experiment_group = 'free_delivery'
            THEN night_orders_per_assigned_user END
        ) AS free_delivery_rate,
        MAX(
            CASE WHEN experiment_group = 'control'
            THEN night_orders_per_assigned_user END
        ) AS control_rate
    FROM group_metrics
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.night_orders,
    ROUND(g.night_orders_per_assigned_user, 4)
        AS night_orders_per_assigned_user,
    CASE
        WHEN g.experiment_group = 'free_delivery'
        THEN ROUND(
            100.0 * (r.free_delivery_rate / r.control_rate - 1),
            2
        )
        ELSE NULL
    END AS lift_vs_control_pct
FROM group_metrics g
CROSS JOIN group_rates r;
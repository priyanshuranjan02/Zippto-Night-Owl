SET TimeZone = 'Asia/Kolkata';

-- ============================================================
-- 1. NIGHT ORDER ECONOMICS BY EXPERIMENT GROUP
-- ============================================================

CREATE OR REPLACE VIEW v_experiment_night_order_economics AS
SELECT
    a.customer_id,
    a.experiment_group,
    a.assigned_at,

    o.order_id,
    o.store_id,
    o.city,
    o.order_ts_ist,
    o.order_date_ist,
    o.order_hour_ist,

    o.gmv,
    o.discount,
    o.delivery_fee,
    o.refund_gmv,
    o.net_gmv,
    o.net_revenue,

    o.rider_cost,
    o.packaging_cost,

    sn.night_order_count AS store_night_orders,

    CASE
        WHEN sn.night_order_count > 0
        THEN cs.night_store_cost_per_store_per_night_inr
             / sn.night_order_count
        ELSE 0
    END AS allocated_night_store_cost,

    o.net_revenue
        - o.rider_cost
        - o.packaging_cost
        - CASE
            WHEN sn.night_order_count > 0
            THEN cs.night_store_cost_per_store_per_night_inr
                 / sn.night_order_count
            ELSE 0
          END AS contribution_margin

FROM v_order_economics_since_launch o

JOIN experiment_assignment a
    ON o.customer_id = a.customer_id

LEFT JOIN v_store_night_order_counts sn
    ON o.store_id = sn.store_id
   AND o.order_date_ist = sn.night_date

CROSS JOIN cost_sheet cs

WHERE o.hour_band = 'night';


-- ============================================================
-- 2. USER-LEVEL EXPERIMENT METRICS
-- Include users with ZERO night orders
-- ============================================================

CREATE OR REPLACE VIEW v_experiment_user_metrics AS

WITH customer_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(net_gmv) AS night_net_gmv,
        SUM(net_revenue) AS night_net_revenue,
        SUM(delivery_fee) AS delivery_fee_total,
        SUM(contribution_margin) AS night_contribution_margin,
        SUM(allocated_night_store_cost) AS night_store_cost
    FROM v_experiment_night_order_economics
    GROUP BY customer_id
)

SELECT
    a.customer_id,
    a.experiment_group,
    a.assigned_at,

    COALESCE(o.night_orders, 0) AS night_orders,

    COALESCE(o.night_gmv, 0) AS night_gmv,
    COALESCE(o.night_net_gmv, 0) AS night_net_gmv,
    COALESCE(o.night_net_revenue, 0) AS night_net_revenue,

    COALESCE(o.delivery_fee_total, 0) AS delivery_fee_total,

    COALESCE(o.night_contribution_margin, 0)
        AS night_contribution_margin,

    COALESCE(o.night_store_cost, 0) AS night_store_cost,

    CASE
        WHEN COALESCE(o.night_orders, 0) > 0
        THEN TRUE
        ELSE FALSE
    END AS night_converted

FROM experiment_assignment a

LEFT JOIN customer_orders o
    ON a.customer_id = o.customer_id;


-- ============================================================
-- 3. RANDOMIZATION BALANCE DATA
-- ============================================================

CREATE OR REPLACE VIEW v_experiment_randomization_base AS

WITH pre_launch AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv,
        AVG(gmv) AS pre_aov
    FROM v_delivered_orders
    WHERE order_ts_ist < TIMESTAMPTZ '2026-09-28 00:00:00+05:30'
    GROUP BY customer_id
)

SELECT
    a.customer_id,
    a.experiment_group,
    a.assigned_at,

    c.city,
    c.signup_date,

    DATE_DIFF(
        'day',
        c.signup_date,
        DATE '2026-09-28'
    ) AS signup_age_days,

    COALESCE(p.pre_orders, 0) AS pre_orders,
    COALESCE(p.pre_gmv, 0) AS pre_gmv,
    COALESCE(p.pre_aov, 0) AS pre_aov

FROM experiment_assignment a

LEFT JOIN customers c
    ON a.customer_id = c.customer_id

LEFT JOIN pre_launch p
    ON a.customer_id = p.customer_id;


-- ============================================================
-- 4. WEEKLY USER-LEVEL EXPERIMENT PANEL
-- Eight weeks, retaining users with zero weekly orders
-- ============================================================

CREATE OR REPLACE VIEW v_experiment_user_week AS

WITH weeks AS (
    SELECT
        CAST(week_index AS INTEGER) AS week_index,

        DATE '2026-09-28'
            + CAST((week_index - 1) * 7 AS INTEGER) AS week_start

    FROM range(1, 9) AS r(week_index)
),

weekly_orders AS (
    SELECT
        customer_id,

        CAST(
            FLOOR(
                DATE_DIFF(
                    'day',
                    DATE '2026-09-28',
                    order_date_ist
                ) / 7.0
            ) AS INTEGER
        ) + 1 AS week_index,

        COUNT(*) AS night_orders

    FROM v_experiment_night_order_economics

    GROUP BY customer_id, week_index
)

SELECT
    a.customer_id,
    a.experiment_group,

    w.week_index,
    w.week_start,

    COALESCE(o.night_orders, 0) AS night_orders

FROM experiment_assignment a

CROSS JOIN weeks w

LEFT JOIN weekly_orders o
    ON a.customer_id = o.customer_id
   AND w.week_index = o.week_index;


-- ============================================================
-- 5. EXPERIMENT MARGIN COMPONENTS BY ASSIGNED USER
-- Preserve all assigned users, including zero-order users
-- ============================================================

CREATE OR REPLACE VIEW v_experiment_user_margin_components AS

WITH user_margin AS (
    SELECT
        customer_id,

        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(allocated_night_store_cost) AS allocated_store_cost

    FROM v_experiment_night_order_economics
    GROUP BY customer_id
)

SELECT
    a.customer_id,
    a.experiment_group,

    COALESCE(m.net_revenue, 0) AS net_revenue,
    COALESCE(m.rider_cost, 0) AS rider_cost,
    COALESCE(m.packaging_cost, 0) AS packaging_cost,
    COALESCE(m.allocated_store_cost, 0) AS allocated_store_cost,

    COALESCE(m.net_revenue, 0)
        - COALESCE(m.rider_cost, 0)
        - COALESCE(m.packaging_cost, 0)
        AS variable_contribution_margin,

    COALESCE(m.net_revenue, 0)
        - COALESCE(m.rider_cost, 0)
        - COALESCE(m.packaging_cost, 0)
        - COALESCE(m.allocated_store_cost, 0)
        AS fully_loaded_contribution_margin

FROM experiment_assignment a

LEFT JOIN user_margin m
    ON a.customer_id = m.customer_id;
CREATE OR REPLACE VIEW v_unit_economics_by_city_and_band AS
SELECT
    city,
    hour_band,
    order_count,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(total_rider_cost, 2) AS rider_cost,
    ROUND(total_packaging_cost, 2) AS packaging_cost,
    ROUND(night_store_cost, 2) AS night_store_cost,
    ROUND(total_contribution_margin, 2)
        AS total_contribution_margin,
    ROUND(
        total_contribution_margin / NULLIF(order_count, 0),
        2
    ) AS contribution_margin_per_order
FROM v_city_hour_band_economics;
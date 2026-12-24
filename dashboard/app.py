from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "zippto_analytics.duckdb"
REPORT_DIR = ROOT / "reports" / "experiment_analysis"

st.set_page_config(
    page_title="Zippto | Night Owl",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .block-container {
            max-width: 1480px;
            padding-top: 1.8rem;
            padding-bottom: 3rem;
        }
        h1, h2, h3 {
            letter-spacing: -0.025em;
        }
        [data-testid="stMetric"] {
            background: rgba(128, 128, 128, 0.07);
            border: 1px solid rgba(128, 128, 128, 0.16);
            padding: 15px 17px;
            border-radius: 12px;
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.88rem;
        }
        div[data-testid="stTabs"] button {
            font-weight: 600;
        }
        .eyebrow {
            text-transform: uppercase;
            letter-spacing: 0.12em;
            font-size: 0.72rem;
            font-weight: 700;
            opacity: 0.68;
        }
        .insight {
            border-left: 3px solid #e6a23c;
            padding: 0.6rem 1rem;
            background: rgba(230, 162, 60, 0.08);
            border-radius: 0 8px 8px 0;
            margin: 0.5rem 0 1rem 0;
        }
        .muted {
            opacity: 0.68;
            font-size: 0.88rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_connection():
    if not DB_PATH.is_file():
        raise FileNotFoundError(
            f"DuckDB database not found at {DB_PATH}. "
            "Run the data pipeline commands in the project README."
        )
    return duckdb.connect(str(DB_PATH), read_only=True)


@st.cache_data(ttl=300, show_spinner=False)
def query_df(sql: str, params: tuple = ()):
    con = get_connection()
    return con.execute(sql, list(params)).fetchdf()


def money(value, decimals=2):
    if pd.isna(value):
        return "—"
    return f"₹{value:,.{decimals}f}"


def number(value):
    if pd.isna(value):
        return "—"
    return f"{value:,.0f}"


def pct(value):
    if pd.isna(value):
        return "—"
    return f"{value:.2f}%"


def add_city_filter(selected_cities, all_cities):
    if not selected_cities or set(selected_cities) == set(all_cities):
        return "", ()
    placeholders = ", ".join(["?"] * len(selected_cities))
    return f" AND city IN ({placeholders})", tuple(selected_cities)


def load_experiment_report(filename):
    path = REPORT_DIR / filename
    if not path.is_file():
        return None
    return pd.read_csv(path)


def style_chart(fig, height=360):
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=42, b=8),
        legend_title_text="",
        hoverlabel=dict(namelength=-1),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(size=12),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.16)")
    return fig


# -------------------------------------------------------------------
# DATABASE CHECKS
# -------------------------------------------------------------------

try:
    con = get_connection()
    available_views = set(
        query_df(
            """
            SELECT table_name
            FROM information_schema.views
            WHERE table_schema = 'main'
            """
        )["table_name"].tolist()
    )
except Exception as exc:
    st.error(f"Unable to open the analytics database: {exc}")
    st.stop()


required_views = {
    "v_delivered_orders",
    "v_delivered_orders_since_launch",
    "v_delivered_orders_since_launch_with_refunds",
    "v_city_hour_band_economics",
    "v_experiment_user_metrics",
    "v_experiment_user_margin_components",
    "v_experiment_user_week",
}

missing_views = sorted(required_views - available_views)

if missing_views:
    st.error("Some analytics views are missing from the DuckDB database.")
    st.code("\n".join(missing_views))
    st.info(
        "Re-run the SQL pipeline: 01_clean_analytics.sql, "
        "02_business_questions.sql and 04_experiment_analysis.sql."
    )
    st.stop()


# -------------------------------------------------------------------
# FILTERS
# -------------------------------------------------------------------

all_cities = query_df(
    """
    SELECT DISTINCT city
    FROM v_delivered_orders_since_launch
    ORDER BY city
    """
)["city"].tolist()

st.sidebar.markdown("## 🌙 Night Owl")
st.sidebar.caption("Zippto executive analytics")
selected_cities = st.sidebar.multiselect(
    "Cities",
    options=all_cities,
    default=all_cities,
    help="Filters operational and city-level metrics. "
         "The randomized experiment remains an all-city analysis.",
)

city_sql, city_params = add_city_filter(selected_cities, all_cities)

st.sidebar.divider()
st.sidebar.markdown("**Analysis scope**")
st.sidebar.caption("Launch date: 28 September 2026")
st.sidebar.caption("Night window: 00:00–04:00 IST")
st.sidebar.caption("Data: delivered orders, post-launch")
st.sidebar.divider()
st.sidebar.caption("Zippto Night Owl · Decision dashboard")


# -------------------------------------------------------------------
# OPERATIONAL DATA
# -------------------------------------------------------------------

stats = query_df(
    f"""
    SELECT
        COUNT(*) AS post_launch_orders,
        COUNT(*) FILTER (
            WHERE hour_band = 'night'
        ) AS night_orders,
        ROUND(
            100.0 * COUNT(*) FILTER (
                WHERE hour_band = 'night'
            ) / NULLIF(COUNT(*), 0),
            2
        ) AS night_share_pct
    FROM v_delivered_orders_since_launch
    WHERE 1 = 1 {city_sql}
    """,
    city_params,
).iloc[0]

all_period_orders = query_df(
    "SELECT COUNT(*) AS n FROM v_delivered_orders"
).iloc[0]["n"]

performance = query_df(
    f"""
    SELECT
        hour_band,
        COUNT(*) AS order_count,
        AVG(gmv) AS average_order_value,
        AVG(
            CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END
        ) * 100 AS on_time_pct
    FROM v_delivered_orders_since_launch
    WHERE 1 = 1 {city_sql}
    GROUP BY hour_band
    ORDER BY CASE WHEN hour_band = 'night' THEN 1 ELSE 2 END
    """,
    city_params,
)

refunds = query_df(
    f"""
    SELECT
        hour_band,
        SUM(gmv) AS gross_gmv,
        -SUM(refund_gmv) AS refunded_gmv,
        100.0 * (-SUM(refund_gmv)) / NULLIF(SUM(gmv), 0)
            AS refund_rate_pct
    FROM v_delivered_orders_since_launch_with_refunds
    WHERE 1 = 1 {city_sql}
    GROUP BY hour_band
    """,
    city_params,
)

city_gmv = query_df(
    f"""
    SELECT
        city,
        SUM(net_gmv) AS net_gmv
    FROM v_delivered_orders_since_launch_with_refunds
    WHERE 1 = 1 {city_sql}
    GROUP BY city
    ORDER BY net_gmv DESC
    """,
    city_params,
)

economics = query_df(
    f"""
    SELECT
        city,
        hour_band,
        SUM(order_count) AS order_count,
        SUM(net_revenue) AS net_revenue,
        SUM(total_rider_cost) AS rider_cost,
        SUM(total_packaging_cost) AS packaging_cost,
        SUM(night_store_cost) AS night_store_cost,
        SUM(total_contribution_margin) AS total_contribution_margin,
        SUM(total_contribution_margin)
            / NULLIF(SUM(order_count), 0) AS cm_per_order
    FROM v_city_hour_band_economics
    WHERE 1 = 1 {city_sql}
    GROUP BY city, hour_band
    ORDER BY city,
        CASE WHEN hour_band = 'night' THEN 1 ELSE 2 END
    """,
    city_params,
)

repeat = query_df(
    f"""
    WITH customer_night_orders AS (
        SELECT
            customer_id,
            COUNT(*) AS night_order_count
        FROM v_delivered_orders_since_launch
        WHERE hour_band = 'night' {city_sql}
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
    city_params,
).iloc[0]


# Aggregate contribution margin across selected cities by band.
band_economics = (
    economics.groupby("hour_band", as_index=False)
    .agg(
        order_count=("order_count", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        night_store_cost=("night_store_cost", "sum"),
        total_contribution_margin=("total_contribution_margin", "sum"),
    )
)

band_economics["cm_per_order"] = (
    band_economics["total_contribution_margin"]
    / band_economics["order_count"]
)


def band_value(frame, band, column):
    selected = frame.loc[frame["hour_band"] == band, column]
    return float(selected.iloc[0]) if not selected.empty else float("nan")


night_cm = band_value(band_economics, "night", "cm_per_order")
day_cm = band_value(band_economics, "day", "cm_per_order")
night_aov = band_value(performance, "night", "average_order_value")
day_aov = band_value(performance, "day", "average_order_value")
night_on_time = band_value(performance, "night", "on_time_pct")
day_on_time = band_value(performance, "day", "on_time_pct")
night_refund = band_value(refunds, "night", "refund_rate_pct")
day_refund = band_value(refunds, "day", "refund_rate_pct")


# -------------------------------------------------------------------
# EXPERIMENT DATA - ALL CITIES, ALL ASSIGNED USERS
# -------------------------------------------------------------------

experiment = query_df(
    """
    SELECT
        u.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(u.night_orders) AS night_orders,
        SUM(u.night_orders) * 1.0 / COUNT(*)
            AS orders_per_assigned_user,
        AVG(
            CASE WHEN u.night_converted THEN 1.0 ELSE 0.0 END
        ) * 100 AS conversion_pct,
        SUM(u.night_gmv) / NULLIF(SUM(u.night_orders), 0)
            AS night_aov
    FROM v_experiment_user_metrics u
    GROUP BY u.experiment_group
    ORDER BY u.experiment_group
    """
)

experiment_margin = query_df(
    """
    SELECT
        experiment_group,
        AVG(variable_contribution_margin)
            AS variable_cm_per_assigned_user,
        AVG(fully_loaded_contribution_margin)
            AS fully_loaded_cm_per_assigned_user,
        AVG(allocated_store_cost)
            AS allocated_store_cost_per_assigned_user
    FROM v_experiment_user_margin_components
    GROUP BY experiment_group
    """
)

experiment = experiment.merge(
    experiment_margin,
    on="experiment_group",
    how="left",
)

weekly = query_df(
    """
    SELECT
        week_index,
        experiment_group,
        AVG(night_orders) AS orders_per_assigned_user
    FROM v_experiment_user_week
    GROUP BY week_index, experiment_group
    ORDER BY week_index, experiment_group
    """
)

effect_estimates = load_experiment_report("effect_estimates.csv")
weekly_effects = load_experiment_report("weekly_effects.csv")


# -------------------------------------------------------------------
# HEADER
# -------------------------------------------------------------------

st.markdown('<div class="eyebrow">Executive decision dashboard</div>',
            unsafe_allow_html=True)

st.title("ZIPPTO  /  NIGHT OWL 🌙")
st.markdown(
    "### Are late-night orders creating sustainable contribution margin?"
)

st.caption(
    "Post-launch operating performance · 28 Sep 2026 onward · "
    "Night = 00:00–04:00 IST"
)

st.divider()


# -------------------------------------------------------------------
# TABS
# -------------------------------------------------------------------

overview_tab, city_tab, experiment_tab, methodology_tab = st.tabs(
    [
        "Executive Overview",
        "City Economics",
        "Free-Delivery Experiment",
        "Methodology",
    ]
)


# -------------------------------------------------------------------
# TAB 1: EXECUTIVE OVERVIEW
# -------------------------------------------------------------------

with overview_tab:
    st.subheader("Operating snapshot")

    st.caption(
        f"{number(stats['post_launch_orders'])} post-launch delivered orders "
        f"for the selected city scope. "
        f"The complete 16-week dataset contains {number(all_period_orders)} "
        "cleaned delivered orders."
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric(
        "Post-launch orders",
        number(stats["post_launch_orders"]),
    )
    k2.metric(
        "Night order share",
        pct(stats["night_share_pct"]),
        help="Share of delivered orders placed from 00:00 to before 04:00 IST.",
    )
    k3.metric(
        "Night CM / order",
        money(night_cm),
        delta="Below break-even" if night_cm < 0 else "Positive",
        delta_color="inverse" if night_cm < 0 else "normal",
    )
    k4.metric(
        "Day CM / order",
        money(day_cm),
        delta="Positive" if day_cm > 0 else "Negative",
        delta_color="normal" if day_cm > 0 else "inverse",
    )

    st.markdown(
        f"""
        <div class="insight">
        <b>Executive signal:</b> Night orders account for
        {pct(stats['night_share_pct'])} of post-launch deliveries, but
        night contribution margin is {money(night_cm)} per order,
        compared with {money(day_cm)} during the day.
        </div>
        """,
        unsafe_allow_html=True,
    )

    left, right = st.columns(2)

    with left:
        st.markdown("#### Net GMV by city")
        fig = px.bar(
            city_gmv,
            x="city",
            y="net_gmv",
            text_auto=".3s",
            color="net_gmv",
            color_continuous_scale="Blues",
        )
        fig.update_layout(coloraxis_showscale=False)
        fig.update_yaxes(title="Net GMV (₹)")
        fig.update_xaxes(title="")
        st.plotly_chart(style_chart(fig), use_container_width=True)

    with right:
        st.markdown("#### Average order value")
        aov_chart = performance.copy()
        fig = px.bar(
            aov_chart,
            x="hour_band",
            y="average_order_value",
            color="hour_band",
            text_auto=".2f",
            color_discrete_map={"day": "#4C78A8", "night": "#F2A541"},
        )
        fig.update_layout(showlegend=False)
        fig.update_xaxes(title="")
        fig.update_yaxes(title="Average order value (₹)")
        st.plotly_chart(style_chart(fig), use_container_width=True)

    left, right = st.columns(2)

    with left:
        st.markdown("#### On-time delivery")
        on_time_chart = performance.copy()
        fig = px.bar(
            on_time_chart,
            x="hour_band",
            y="on_time_pct",
            color="hour_band",
            text_auto=".2f",
            color_discrete_map={"day": "#4C78A8", "night": "#F2A541"},
        )
        fig.update_layout(showlegend=False)
        fig.update_xaxes(title="")
        fig.update_yaxes(title="On-time orders (%)", ticksuffix="%", range=[0, 100])
        st.plotly_chart(style_chart(fig), use_container_width=True)

    with right:
        st.markdown("#### Refund rate")
        fig = px.bar(
            refunds,
            x="hour_band",
            y="refund_rate_pct",
            color="hour_band",
            text_auto=".2f",
            color_discrete_map={"day": "#4C78A8", "night": "#F2A541"},
        )
        fig.update_layout(showlegend=False)
        fig.update_xaxes(title="")
        fig.update_yaxes(title="Refunded GMV / gross GMV (%)", ticksuffix="%")
        st.plotly_chart(style_chart(fig), use_container_width=True)

    st.markdown("#### Customer repeat behaviour")
    r1, r2, r3 = st.columns(3)
    r1.metric("Customers with night orders", number(repeat["customers_with_night_orders"]))
    r2.metric("Repeat night customers", number(repeat["repeat_night_customers"]))
    r3.metric("Night repeat rate", pct(repeat["repeat_rate_pct"]))


# -------------------------------------------------------------------
# TAB 2: CITY ECONOMICS
# -------------------------------------------------------------------

with city_tab:
    st.subheader("Contribution margin by city and hour band")
    st.caption(
        "Contribution margin includes net revenue, rider cost, packaging "
        "and allocated night-store operating cost."
    )

    if economics.empty:
        st.warning("No city economics available for the selected filters.")
    else:
        fig = px.bar(
            economics,
            x="city",
            y="cm_per_order",
            color="hour_band",
            barmode="group",
            text_auto=".2f",
            color_discrete_map={"day": "#4C78A8", "night": "#F2A541"},
        )
        fig.add_hline(y=0, line_dash="dash", line_color="gray")
        fig.update_xaxes(title="")
        fig.update_yaxes(title="Contribution margin per order (₹)")
        st.plotly_chart(style_chart(fig, 420), use_container_width=True)

        st.markdown("#### Night unit economics by city")
        night_city = economics[economics["hour_band"] == "night"].copy()
        night_city = night_city.sort_values("cm_per_order")

        display_night = night_city[
            [
                "city",
                "order_count",
                "net_revenue",
                "rider_cost",
                "packaging_cost",
                "night_store_cost",
                "total_contribution_margin",
                "cm_per_order",
            ]
        ].rename(
            columns={
                "city": "City",
                "order_count": "Night orders",
                "net_revenue": "Net revenue (₹)",
                "rider_cost": "Rider cost (₹)",
                "packaging_cost": "Packaging (₹)",
                "night_store_cost": "Night-store cost (₹)",
                "total_contribution_margin": "Total CM (₹)",
                "cm_per_order": "CM / order (₹)",
            }
        )

        st.dataframe(
            display_night.style.format(
                {
                    "Net revenue (₹)": "₹{:,.2f}",
                    "Rider cost (₹)": "₹{:,.2f}",
                    "Packaging (₹)": "₹{:,.2f}",
                    "Night-store cost (₹)": "₹{:,.2f}",
                    "Total CM (₹)": "₹{:,.2f}",
                    "CM / order (₹)": "₹{:,.2f}",
                    "Night orders": "{:,.0f}",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("#### Revenue and cost components")
        component_data = band_economics.melt(
            id_vars="hour_band",
            value_vars=[
                "net_revenue",
                "rider_cost",
                "packaging_cost",
                "night_store_cost",
            ],
            var_name="component",
            value_name="amount",
        )
        component_labels = {
            "net_revenue": "Net revenue",
            "rider_cost": "Rider cost",
            "packaging_cost": "Packaging cost",
            "night_store_cost": "Night-store cost",
        }
        component_data["component"] = component_data["component"].map(
            component_labels
        )

        fig = px.bar(
            component_data,
            x="hour_band",
            y="amount",
            color="component",
            barmode="group",
            color_discrete_sequence=[
                "#4C78A8",
                "#E45756",
                "#72B7B2",
                "#F2A541",
            ],
        )
        fig.update_xaxes(title="")
        fig.update_yaxes(title="Amount (₹)")
        st.plotly_chart(style_chart(fig, 400), use_container_width=True)

        worst_city = night_city.iloc[0]
        st.markdown(
            f"""
            <div class="insight">
            <b>City requiring attention:</b> {worst_city['city']} has the
            lowest night contribution margin per order at
            {money(worst_city['cm_per_order'])}.
            </div>
            """,
            unsafe_allow_html=True,
        )


# -------------------------------------------------------------------
# TAB 3: FREE-DELIVERY EXPERIMENT
# -------------------------------------------------------------------

with experiment_tab:
    st.subheader("Free delivery: demand versus profitability")
    st.caption(
        "All-city randomized experiment · 42,000 assigned users · "
        "Eight weeks · Intention-to-treat user-level analysis"
    )

    control = experiment.loc[
        experiment["experiment_group"] == "control"
    ]

    treatment = experiment.loc[
        experiment["experiment_group"] == "free_delivery"
    ]

    if control.empty or treatment.empty:
        st.warning("Could not find both experiment groups.")

    else:
        c = control.iloc[0]
        t = treatment.iloc[0]

        frequency_lift = (
            t["orders_per_assigned_user"]
            / c["orders_per_assigned_user"] - 1
        ) * 100

        variable_cm_difference = (
            t["variable_cm_per_assigned_user"]
            - c["variable_cm_per_assigned_user"]
        )

        conversion_difference = (
            t["conversion_pct"] - c["conversion_pct"]
        )

        # -----------------------------------------------------------
        # EXPERIMENT KPI CARDS
        # -----------------------------------------------------------

        e1, e2, e3, e4 = st.columns(4)

        e1.metric(
            "Assigned users",
            number(experiment["assigned_users"].sum())
        )

        e2.metric(
            "Night order frequency lift",
            pct(frequency_lift)
        )

        e3.metric(
            "Conversion difference",
            f"{conversion_difference:+.2f} pp"
        )

        e4.metric(
            "Variable CM / user difference",
            money(variable_cm_difference),
            delta="Treatment minus control",
            delta_color=(
                "inverse"
                if variable_cm_difference < 0
                else "normal"
            )
        )

        # -----------------------------------------------------------
        # CONTROL VERSUS FREE DELIVERY
        # -----------------------------------------------------------

        st.markdown("#### Control versus free delivery")

        group_display = experiment.copy()

        group_display["Group"] = group_display[
            "experiment_group"
        ].map(
            {
                "control": "Control",
                "free_delivery": "Free delivery",
            }
        )

        metric_columns = st.columns(2)

        with metric_columns[0]:

            fig = px.bar(
                group_display,
                x="Group",
                y="orders_per_assigned_user",
                color="Group",
                text_auto=".4f",
                color_discrete_map={
                    "Control": "#4C78A8",
                    "Free delivery": "#F2A541",
                },
            )

            fig.update_layout(showlegend=False)
            fig.update_xaxes(title="")
            fig.update_yaxes(
                title="Night orders per assigned user"
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True
            )

        with metric_columns[1]:

            margin_long = group_display.melt(
                id_vars="Group",
                value_vars=[
                    "variable_cm_per_assigned_user",
                    "fully_loaded_cm_per_assigned_user",
                ],
                var_name="margin_type",
                value_name="margin",
            )

            margin_long["margin_type"] = margin_long[
                "margin_type"
            ].map(
                {
                    "variable_cm_per_assigned_user": "Variable CM",
                    "fully_loaded_cm_per_assigned_user": "Fully loaded CM",
                }
            )

            fig = px.bar(
                margin_long,
                x="Group",
                y="margin",
                color="margin_type",
                barmode="group",
                color_discrete_sequence=[
                    "#72B7B2",
                    "#E45756",
                ],
                labels={
                    "margin": "CM per assigned user (₹)"
                },
            )

            fig.add_hline(
                y=0,
                line_dash="dash",
                line_color="gray"
            )

            fig.update_xaxes(title="")
            fig.update_yaxes(
                title="Contribution margin per assigned user (₹)"
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True
            )

        # -----------------------------------------------------------
        # WEEKLY NIGHT ORDER FREQUENCY
        # -----------------------------------------------------------

        st.markdown("#### Weekly night-order frequency")

        weekly_display = weekly.copy()

        weekly_display["Group"] = weekly_display[
            "experiment_group"
        ].map(
            {
                "control": "Control",
                "free_delivery": "Free delivery",
            }
        )

        fig = px.line(
            weekly_display,
            x="week_index",
            y="orders_per_assigned_user",
            color="Group",
            markers=True,
            color_discrete_map={
                "Control": "#4C78A8",
                "Free delivery": "#F2A541",
            },
        )

        fig.update_xaxes(
            title="Experiment week",
            tickmode="linear",
            dtick=1,
        )

        fig.update_yaxes(
            title="Night orders per assigned user"
        )

        st.plotly_chart(
            style_chart(fig, 390),
            use_container_width=True
        )

        # -----------------------------------------------------------
        # TREATMENT EFFECT BY WEEK
        # -----------------------------------------------------------

        if weekly_effects is not None:

            st.markdown("#### Treatment effect by week")

            effects = weekly_effects.copy()

            fig = go.Figure()

            fig.add_trace(
                go.Scatter(
                    x=effects["week_index"],
                    y=effects["frequency_difference"],
                    mode="lines+markers",
                    name="Treatment − control",
                    line=dict(
                        color="#F2A541",
                        width=3
                    ),
                    error_y=dict(
                        type="data",
                        symmetric=False,
                        array=(
                            effects["ci95_upper"]
                            - effects["frequency_difference"]
                        ),
                        arrayminus=(
                            effects["frequency_difference"]
                            - effects["ci95_lower"]
                        ),
                    ),
                )
            )

            fig.add_hline(
                y=0,
                line_dash="dash",
                line_color="gray"
            )

            fig.update_xaxes(
                title="Experiment week",
                tickmode="linear",
                dtick=1,
            )

            fig.update_yaxes(
                title="Difference in orders per assigned user"
            )

            st.plotly_chart(
                style_chart(fig, 360),
                use_container_width=True
            )

            sig_weeks = int(
                effects["significant_holm"].sum()
            )

            st.caption(
                f"{sig_weeks} of 8 weekly comparisons remain "
                "significant after Holm correction. The estimated "
                "frequency advantage approaches zero by week 8."
            )

        # -----------------------------------------------------------
        # STATISTICAL EVIDENCE
        # -----------------------------------------------------------

        st.markdown("#### Statistical evidence")

        if effect_estimates is not None:

            effect_display = effect_estimates.copy()

            effect_display["metric"] = effect_display[
                "metric"
            ].replace(
                {
                    "night_conversion": "Night conversion",
                    "night_orders_per_user": "Night orders per user",
                    "variable_cm_per_assigned_user": (
                        "Variable CM per assigned user"
                    ),
                    "fully_loaded_cm_per_assigned_user": (
                        "Fully loaded CM per assigned user"
                    ),
                    "night_order_aov": "Night average order value",
                }
            )

            # -------------------------------------------------------
            # METRIC UNITS
            # -------------------------------------------------------

            unit_map = {
                "Night conversion": "Percentage points",
                "Night orders per user": "Orders / assigned user",
                "Variable CM per assigned user": "₹ / assigned user",
                "Fully loaded CM per assigned user": (
                    "₹ / assigned user"
                ),
                "Night average order value": "₹ / order",
            }

            effect_display["Unit"] = (
                effect_display["metric"].map(unit_map)
            )

            # -------------------------------------------------------
            # RENAME COLUMNS
            # -------------------------------------------------------

            effect_display = effect_display[
                [
                    "metric",
                    "Unit",
                    "difference",
                    "ci95_lower",
                    "ci95_upper",
                    "p_value",
                    "method",
                ]
            ].rename(
                columns={
                    "metric": "Metric",
                    "difference": "Difference",
                    "ci95_lower": "95% CI lower",
                    "ci95_upper": "95% CI upper",
                    "p_value": "P-value",
                    "method": "Method",
                }
            )

            # -------------------------------------------------------
            # UNIT-AWARE NUMERIC PRECISION
            # -------------------------------------------------------

            def precision_for_unit(unit):
                if unit == "Percentage points":
                    return 3

                if unit == "Orders / assigned user":
                    return 4

                return 2

            def format_signed(value, precision):
                format_spec = "+." + str(precision) + "f"
                return format(float(value), format_spec)

            effect_display["Difference"] = effect_display.apply(
                lambda row: format_signed(
                    row["Difference"],
                    precision_for_unit(row["Unit"])
                ),
                axis=1,
            )

            effect_display["95% CI"] = effect_display.apply(
                lambda row: (
                    "["
                    + format_signed(
                        row["95% CI lower"],
                        precision_for_unit(row["Unit"])
                    )
                    + ", "
                    + format_signed(
                        row["95% CI upper"],
                        precision_for_unit(row["Unit"])
                    )
                    + "]"
                ),
                axis=1,
            )

            # -------------------------------------------------------
            # COMPACT STATISTICAL TABLE
            # -------------------------------------------------------

            st.dataframe(
                effect_display[
                    [
                        "Metric",
                        "Unit",
                        "Difference",
                        "95% CI",
                        "P-value",
                    ]
                ].style.format(
                    {
                        "P-value": "{:.4g}",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

            # -------------------------------------------------------
            # EXPANDABLE STATISTICAL METHODS
            # -------------------------------------------------------

            with st.expander(
                "Statistical methods and tests"
            ):

                for metric, method in effect_display[
                    ["Metric", "Method"]
                ].itertuples(
                    index=False,
                    name=None
                ):

                    st.markdown(f"**{metric}**")
                    st.caption(method)

        else:

            st.warning(
                "The statistical report CSV is missing. "
                "Run the experiment analysis pipeline "
                "to regenerate it."
            )

        # -----------------------------------------------------------
        # BUSINESS INTERPRETATION
        # -----------------------------------------------------------

        st.markdown(
            """
            <div class="insight">
                <b>Experiment interpretation:</b>
                Free delivery increased night-order frequency,
                but did not significantly improve conversion or AOV.
                Variable contribution margin per assigned user was
                lower in the treatment group. The frequency advantage
                faded over the eight-week observation period.
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.caption(
            "Fully loaded contribution margin includes allocated "
            "shared night-store costs. It is an accounting comparison, "
            "not a separate causal estimate of incremental fixed costs."
        )


# -------------------------------------------------------------------
# TAB 4: METHODOLOGY
# -------------------------------------------------------------------

with methodology_tab:
    st.subheader("Definitions and analytical guardrails")

    st.markdown("#### Business definitions")
    definitions = pd.DataFrame(
        [
            ["Night order", "Order placed from 00:00 to before 04:00 IST."],
            ["Launch date", "28 September 2026, 00:00 IST."],
            ["Net GMV", "Gross merchandise value less linked refunds."],
            [
                "Net revenue",
                "22% × (GMV after refunds − discounts) + delivery fees.",
            ],
            [
                "Variable contribution margin",
                "Net revenue − rider cost − packaging cost.",
            ],
            [
                "Fully loaded night contribution margin",
                "Variable contribution margin − allocated night-store cost.",
            ],
            [
                "Night repeat rate",
                "Share of customers with at least two delivered night orders "
                "among customers with at least one night order.",
            ],
            [
                "Experiment primary outcome",
                "Delivered night orders per assigned user, retaining zero-order users.",
            ],
        ],
        columns=["Metric", "Definition"],
    )
    for metric, definition in definitions.itertuples(index=False, name=None):
        st.markdown(f"**{metric}**")
        st.write(definition)

    st.markdown("#### Important interpretation notes")
    st.markdown(
        """
        - Operational charts use delivered orders from the post-launch period.
        - City filters apply to operational metrics, not the all-city randomized experiment.
        - Refunds are linked to the original delivered order.
        - Operational night contribution margin includes costs for all night-enabled store-nights, including those with zero orders.
        - Experiment-level fully loaded contribution margin allocates shared store-night costs across orders in active store-nights. It is an accounting comparison, not a causal estimate of fixed-cost changes.
        - The experiment is evaluated at assigned-user level; zero-order users remain in the denominator.
        - Statistical significance does not by itself establish commercial value.
        - The observed decline in weekly treatment effect is consistent with a novelty effect, but does not prove that novelty is the only explanation.
        """
    )

    st.markdown("#### Data lineage")
    st.code(
        """
Raw CSV files
    ↓
Data cleaning and validation
    ↓
DuckDB analytical database
    ↓
SQL views: operational metrics and unit economics
    ↓
Experiment analysis and statistical reports
    ↓
Streamlit dashboard
        """.strip(),
        language="text",
    )

    st.caption(
        "Dashboard source: local DuckDB database and committed "
        "aggregate experiment reports. Raw customer-level datasets "
        "are not published."
    )


# -------------------------------------------------------------------
# FOOTER
# -------------------------------------------------------------------

st.divider()
st.caption(
    "ZIPPTO NIGHT OWL  |  Built with Streamlit, DuckDB, Pandas and Plotly  |  "
    "Decision support, not a substitute for financial review"
)
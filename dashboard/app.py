from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ================================================================
# CONFIGURATION
# ================================================================

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "dashboard" / "data"

st.set_page_config(
    page_title="Zippto | Night Owl",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ================================================================
# CUSTOM STYLING
# ================================================================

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


# ================================================================
# HELPER FUNCTIONS
# ================================================================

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


def band_value(frame, band, column):
    selected = frame.loc[
        frame["hour_band"] == band,
        column
    ]

    if selected.empty:
        return float("nan")

    return float(selected.iloc[0])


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
    fig.update_yaxes(
        gridcolor="rgba(128,128,128,0.16)"
    )

    return fig


def precision_for_unit(unit):
    if unit == "Percentage points":
        return 3

    if unit == "Orders / assigned user":
        return 4

    return 2


def format_signed(value, precision):
    format_spec = "+." + str(precision) + "f"
    return format(float(value), format_spec)


# ================================================================
# LOAD AGGREGATED DASHBOARD FILES
# ================================================================

@st.cache_data(show_spinner=False)
def load_dashboard_csv(filename):
    path = DATA_DIR / filename

    if not path.is_file():
        raise FileNotFoundError(
            f"Dashboard data file not found: {path}"
        )

    return pd.read_csv(path)


REQUIRED_FILES = {
    "operational": "operational_metrics.csv",
    "economics": "city_economics.csv",
    "repeat": "repeat_metrics_by_city_scope.csv",
    "overview": "overview.csv",
    "experiment": "experiment_summary.csv",
    "weekly": "weekly_experiment_summary.csv",
    "effects": "experiment_effect_estimates.csv",
    "weekly_effects": "weekly_experiment_effects.csv",
}


REQUIRED_COLUMNS = {
    "operational": {
        "city",
        "hour_band",
        "order_count",
        "gross_gmv",
        "average_order_value",
        "net_gmv",
        "refunded_gmv",
        "on_time_orders",
        "on_time_pct",
        "refund_rate_pct",
    },
    "economics": {
        "city",
        "hour_band",
        "order_count",
        "net_revenue",
        "total_rider_cost",
        "total_packaging_cost",
        "night_store_cost",
        "total_contribution_margin",
        "cm_per_order",
    },
    "repeat": {
        "city_scope",
        "customers_with_night_orders",
        "repeat_night_customers",
        "repeat_rate_pct",
    },
    "overview": {
        "all_period_delivered_orders",
    },
    "experiment": {
        "experiment_group",
        "assigned_users",
        "night_orders",
        "orders_per_assigned_user",
        "conversion_pct",
        "night_aov",
        "variable_cm_per_assigned_user",
        "fully_loaded_cm_per_assigned_user",
        "allocated_store_cost_per_assigned_user",
    },
    "weekly": {
        "week_index",
        "experiment_group",
        "orders_per_assigned_user",
    },
    "effects": {
        "metric",
        "control_value",
        "treatment_value",
        "difference",
        "ci95_lower",
        "ci95_upper",
        "p_value",
        "method",
    },
    "weekly_effects": {
        "week_index",
        "frequency_difference",
        "ci95_lower",
        "ci95_upper",
        "p_value",
        "p_value_holm",
        "significant_holm",
    },
}


try:
    dashboard_data = {
        key: load_dashboard_csv(filename)
        for key, filename in REQUIRED_FILES.items()
    }

except Exception as exc:
    st.error(f"Unable to load dashboard data: {exc}")
    st.info(
        "Run the aggregate export pipeline from the project root:\n\n"
        "`python -m src.export_dashboard_data`"
    )
    st.stop()


# ================================================================
# VALIDATE AGGREGATE FILE SCHEMAS
# ================================================================

for key, expected_columns in REQUIRED_COLUMNS.items():

    frame = dashboard_data[key]

    missing_columns = (
        expected_columns - set(frame.columns)
    )

    if missing_columns:
        st.error(
            f"Invalid dashboard data file: "
            f"{REQUIRED_FILES[key]}. "
            f"Missing columns: {sorted(missing_columns)}"
        )
        st.stop()


# Protect against accidental publication of row-level identifiers.
PROHIBITED_COLUMNS = {
    "customer_id",
    "order_id",
    "store_id",
    "rider_id",
    "assigned_at",
}

for key, frame in dashboard_data.items():

    exposed_columns = (
        PROHIBITED_COLUMNS.intersection(frame.columns)
    )

    if exposed_columns:
        st.error(
            f"Privacy validation failed for "
            f"{REQUIRED_FILES[key]}. "
            f"Unexpected identifier columns: "
            f"{sorted(exposed_columns)}"
        )
        st.stop()


# ================================================================
# PREPARE DATAFRAMES
# ================================================================

operational_all = dashboard_data["operational"].copy()
economics_all = dashboard_data["economics"].copy()

repeat_metrics = dashboard_data["repeat"].copy()
overview = dashboard_data["overview"].copy()

experiment = dashboard_data["experiment"].copy()
weekly = dashboard_data["weekly"].copy()

effect_estimates = dashboard_data["effects"].copy()
weekly_effects = dashboard_data["weekly_effects"].copy()


# ================================================================
# VALIDATE EXPERIMENT GROUPS
# ================================================================

EXPECTED_GROUPS = {
    "control",
    "free_delivery",
}

ACTUAL_GROUPS = set(
    experiment["experiment_group"].dropna().unique()
)

if ACTUAL_GROUPS != EXPECTED_GROUPS:
    st.error(
        "Experiment export must contain exactly "
        "the control and free_delivery groups."
    )
    st.stop()


if len(experiment) != 2:
    st.error(
        "Experiment summary must contain exactly "
        "two aggregate group rows."
    )
    st.stop()


if len(weekly) != 16:
    st.error(
        "Weekly experiment summary must contain "
        "16 rows: eight weeks for two groups."
    )
    st.stop()


if len(weekly_effects) != 8:
    st.error(
        "Weekly experiment effects must contain "
        "exactly eight weekly observations."
    )
    st.stop()


if len(effect_estimates) != 5:
    st.error(
        "Experiment effect estimates must contain "
        "five analytical outcomes."
    )
    st.stop()


# ================================================================
# SIDEBAR AND CITY FILTER
# ================================================================

all_cities = sorted(
    operational_all["city"].dropna().unique().tolist()
)

st.sidebar.markdown("## 🌙 Night Owl")
st.sidebar.caption("Zippto executive analytics")

selected_cities = st.sidebar.multiselect(
    "Cities",
    options=all_cities,
    default=all_cities,
    help=(
        "Filters operational and city-level metrics. "
        "The randomized experiment remains an all-city analysis."
    ),
)


# No city selected: use all cities.
if not selected_cities:
    st.sidebar.info(
        "No cities selected. Showing all cities."
    )
    selected_cities = all_cities


selected_cities = sorted(selected_cities)


# Operational and economic data respond to the filter.
operational = operational_all[
    operational_all["city"].isin(selected_cities)
].copy()

economics = economics_all[
    economics_all["city"].isin(selected_cities)
].copy()


# ================================================================
# OPERATIONAL KPI AGGREGATION
# ================================================================

post_launch_orders = operational["order_count"].sum()

night_orders = operational.loc[
    operational["hour_band"] == "night",
    "order_count"
].sum()

stats = pd.Series({
    "post_launch_orders": post_launch_orders,
    "night_orders": night_orders,
    "night_share_pct": (
        100 * night_orders / post_launch_orders
        if post_launch_orders > 0
        else np.nan
    ),
})


all_period_orders = overview.iloc[0][
    "all_period_delivered_orders"
]


# ================================================================
# DAY / NIGHT PERFORMANCE
# Weighted aggregation preserves the original KPI definitions.
# ================================================================

performance = (
    operational.groupby(
        "hour_band",
        as_index=False
    )
    .agg(
        order_count=("order_count", "sum"),
        on_time_orders=("on_time_orders", "sum"),
    )
)


aov_numerator = (
    operational.assign(
        _aov_total=(
            operational["average_order_value"]
            * operational["order_count"]
        )
    )
    .groupby("hour_band")["_aov_total"]
    .sum()
)


performance["average_order_value"] = (
    performance["hour_band"].map(aov_numerator)
    / performance["order_count"]
)


performance["on_time_pct"] = (
    100
    * performance["on_time_orders"]
    / performance["order_count"]
)


performance = performance.sort_values(
    "hour_band",
    key=lambda s: s.map({"night": 0, "day": 1})
).reset_index(drop=True)


# ================================================================
# REFUND PERFORMANCE
# ================================================================

refunds = (
    operational.groupby(
        "hour_band",
        as_index=False
    )
    .agg(
        gross_gmv=("gross_gmv", "sum"),
        refunded_gmv=("refunded_gmv", "sum"),
    )
)


refunds["refund_rate_pct"] = (
    100
    * refunds["refunded_gmv"]
    / refunds["gross_gmv"]
)


# ================================================================
# NET GMV BY CITY
# ================================================================

city_gmv = (
    operational.groupby(
        "city",
        as_index=False
    )
    .agg(
        net_gmv=("net_gmv", "sum")
    )
    .sort_values(
        "net_gmv",
        ascending=False
    )
)


# ================================================================
# CITY CONTRIBUTION ECONOMICS
# ================================================================

economics["cm_per_order"] = (
    economics["total_contribution_margin"]
    / economics["order_count"]
)


economics = economics.sort_values(
    ["city", "hour_band"]
)


# ================================================================
# CUSTOMER REPEAT METRICS
# Exact city-scope lookup from the exported aggregate table.
# ================================================================

city_scope_key = "|".join(selected_cities)

repeat_match = repeat_metrics.loc[
    repeat_metrics["city_scope"] == city_scope_key
]


if repeat_match.empty:
    st.error(
        "Night repeat metrics are unavailable "
        "for the selected city combination."
    )
    st.stop()


repeat = repeat_match.iloc[0]


# ================================================================
# DAY / NIGHT CONTRIBUTION ECONOMICS
# ================================================================

band_economics = (
    economics.groupby(
        "hour_band",
        as_index=False
    )
    .agg(
        order_count=("order_count", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("total_rider_cost", "sum"),
        packaging_cost=("total_packaging_cost", "sum"),
        night_store_cost=("night_store_cost", "sum"),
        total_contribution_margin=(
            "total_contribution_margin",
            "sum"
        ),
    )
)


band_economics["cm_per_order"] = (
    band_economics["total_contribution_margin"]
    / band_economics["order_count"]
)


night_cm = band_value(
    band_economics,
    "night",
    "cm_per_order"
)

day_cm = band_value(
    band_economics,
    "day",
    "cm_per_order"
)

night_aov = band_value(
    performance,
    "night",
    "average_order_value"
)

day_aov = band_value(
    performance,
    "day",
    "average_order_value"
)

night_on_time = band_value(
    performance,
    "night",
    "on_time_pct"
)

day_on_time = band_value(
    performance,
    "day",
    "on_time_pct"
)

night_refund = band_value(
    refunds,
    "night",
    "refund_rate_pct"
)

day_refund = band_value(
    refunds,
    "day",
    "refund_rate_pct"
)


# ================================================================
# EXPERIMENT DATA
# IMPORTANT: These remain ALL-CITY results.
# ================================================================

experiment = experiment.sort_values(
    "experiment_group"
).reset_index(drop=True)


weekly = weekly.sort_values(
    ["week_index", "experiment_group"]
).reset_index(drop=True)


weekly_effects = weekly_effects.sort_values(
    "week_index"
).reset_index(drop=True)


# ================================================================
# HEADER
# ================================================================

st.markdown(
    '<div class="eyebrow">Executive decision dashboard</div>',
    unsafe_allow_html=True
)

st.title("ZIPPTO  /  NIGHT OWL 🌙")

st.markdown(
    "### Are late-night orders creating sustainable contribution margin?"
)

st.caption(
    "Post-launch operating performance · 28 Sep 2026 onward · "
    "Night = 00:00–04:00 IST"
)

st.divider()


# ================================================================
# TABS
# ================================================================

(
    overview_tab,
    city_tab,
    experiment_tab,
    methodology_tab,
) = st.tabs(
    [
        "Executive Overview",
        "City Economics",
        "Free-Delivery Experiment",
        "Methodology",
    ]
)


# ================================================================
# TAB 1: EXECUTIVE OVERVIEW
# ================================================================

with overview_tab:

    st.subheader("Operating snapshot")

    st.caption(
        f"{number(stats['post_launch_orders'])} "
        "post-launch delivered orders for the selected city scope. "
        f"The complete 16-week dataset contains "
        f"{number(all_period_orders)} cleaned delivered orders."
    )


    # ------------------------------------------------------------
    # KPI CARDS
    # ------------------------------------------------------------

    k1, k2, k3, k4 = st.columns(4)

    k1.metric(
        "Post-launch orders",
        number(stats["post_launch_orders"]),
    )

    k2.metric(
        "Night order share",
        pct(stats["night_share_pct"]),
        help=(
            "Share of delivered orders placed "
            "from 00:00 to before 04:00 IST."
        ),
    )

    k3.metric(
        "Night CM / order",
        money(night_cm),
        delta=(
            "Below break-even"
            if night_cm < 0
            else "Positive"
        ),
        delta_color=(
            "inverse"
            if night_cm < 0
            else "normal"
        ),
    )

    k4.metric(
        "Day CM / order",
        money(day_cm),
        delta=(
            "Positive"
            if day_cm > 0
            else "Negative"
        ),
        delta_color=(
            "normal"
            if day_cm > 0
            else "inverse"
        ),
    )


    # ------------------------------------------------------------
    # EXECUTIVE INSIGHT
    # ------------------------------------------------------------

    st.markdown(
        f"""
        <div class="insight">
            <b>Executive signal:</b>
            Night orders account for
            {pct(stats['night_share_pct'])}
            of post-launch deliveries, but night contribution margin
            is {money(night_cm)} per order, compared with
            {money(day_cm)} during the day.
        </div>
        """,
        unsafe_allow_html=True,
    )


    # ------------------------------------------------------------
    # NET GMV AND AOV
    # ------------------------------------------------------------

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

        fig.update_layout(
            coloraxis_showscale=False
        )

        fig.update_yaxes(
            title="Net GMV (₹)"
        )

        fig.update_xaxes(title="")

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )


    with right:

        st.markdown("#### Average order value")

        fig = px.bar(
            performance,
            x="hour_band",
            y="average_order_value",
            color="hour_band",
            text_auto=".2f",
            color_discrete_map={
                "day": "#4C78A8",
                "night": "#F2A541",
            },
        )

        fig.update_layout(
            showlegend=False
        )

        fig.update_xaxes(title="")

        fig.update_yaxes(
            title="Average order value (₹)"
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )


    # ------------------------------------------------------------
    # ON-TIME DELIVERY AND REFUND RATE
    # ------------------------------------------------------------

    left, right = st.columns(2)

    with left:

        st.markdown("#### On-time delivery")

        fig = px.bar(
            performance,
            x="hour_band",
            y="on_time_pct",
            color="hour_band",
            text_auto=".2f",
            color_discrete_map={
                "day": "#4C78A8",
                "night": "#F2A541",
            },
        )

        fig.update_layout(
            showlegend=False
        )

        fig.update_xaxes(title="")

        fig.update_yaxes(
            title="On-time orders (%)",
            ticksuffix="%",
            range=[0, 100],
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )


    with right:

        st.markdown("#### Refund rate")

        fig = px.bar(
            refunds,
            x="hour_band",
            y="refund_rate_pct",
            color="hour_band",
            text_auto=".2f",
            color_discrete_map={
                "day": "#4C78A8",
                "night": "#F2A541",
            },
        )

        fig.update_layout(
            showlegend=False
        )

        fig.update_xaxes(title="")

        fig.update_yaxes(
            title="Refunded GMV / gross GMV (%)",
            ticksuffix="%",
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )


    # ------------------------------------------------------------
    # CUSTOMER REPEAT BEHAVIOUR
    # ------------------------------------------------------------

    st.markdown("#### Customer repeat behaviour")

    r1, r2, r3 = st.columns(3)

    r1.metric(
        "Customers with night orders",
        number(repeat["customers_with_night_orders"])
    )

    r2.metric(
        "Repeat night customers",
        number(repeat["repeat_night_customers"])
    )

    r3.metric(
        "Night repeat rate",
        pct(repeat["repeat_rate_pct"])
    )


# ================================================================
# TAB 2: CITY ECONOMICS
# ================================================================

with city_tab:

    st.subheader(
        "Contribution margin by city and hour band"
    )

    st.caption(
        "Contribution margin includes net revenue, rider cost, "
        "packaging and allocated night-store operating cost."
    )


    if economics.empty:

        st.warning(
            "No city economics available for the selected filters."
        )

    else:

        # --------------------------------------------------------
        # CITY CONTRIBUTION MARGIN COMPARISON
        # --------------------------------------------------------

        fig = px.bar(
            economics,
            x="city",
            y="cm_per_order",
            color="hour_band",
            barmode="group",
            text_auto=".2f",
            color_discrete_map={
                "day": "#4C78A8",
                "night": "#F2A541",
            },
        )

        fig.add_hline(
            y=0,
            line_dash="dash",
            line_color="gray"
        )

        fig.update_xaxes(title="")

        fig.update_yaxes(
            title="Contribution margin per order (₹)"
        )

        st.plotly_chart(
            style_chart(fig, 420),
            use_container_width=True
        )


        # --------------------------------------------------------
        # NIGHT UNIT ECONOMICS TABLE
        # --------------------------------------------------------

        st.markdown("#### Night unit economics by city")

        night_city = economics[
            economics["hour_band"] == "night"
        ].copy()

        night_city = night_city.sort_values(
            "cm_per_order"
        )

        display_night = night_city[
            [
                "city",
                "order_count",
                "net_revenue",
                "total_rider_cost",
                "total_packaging_cost",
                "night_store_cost",
                "total_contribution_margin",
                "cm_per_order",
            ]
        ].rename(
            columns={
                "city": "City",
                "order_count": "Night orders",
                "net_revenue": "Net revenue (₹)",
                "total_rider_cost": "Rider cost (₹)",
                "total_packaging_cost": "Packaging (₹)",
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


        # --------------------------------------------------------
        # REVENUE AND COST COMPONENTS
        # --------------------------------------------------------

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

        component_data["component"] = (
            component_data["component"].map(
                component_labels
            )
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

        fig.update_yaxes(
            title="Amount (₹)"
        )

        st.plotly_chart(
            style_chart(fig, 400),
            use_container_width=True
        )


        # --------------------------------------------------------
        # WORST-PERFORMING CITY
        # --------------------------------------------------------

        if not night_city.empty:

            worst_city = night_city.iloc[0]

            st.markdown(
                f"""
                <div class="insight">
                    <b>City requiring attention:</b>
                    {worst_city['city']} has the lowest night
                    contribution margin per order at
                    {money(worst_city['cm_per_order'])}.
                </div>
                """,
                unsafe_allow_html=True,
            )


# ================================================================
# TAB 3: FREE-DELIVERY EXPERIMENT
# ================================================================

with experiment_tab:

    st.subheader(
        "Free delivery: demand versus profitability"
    )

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

        st.warning(
            "Could not find both experiment groups."
        )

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
            t["conversion_pct"]
            - c["conversion_pct"]
        )


        # --------------------------------------------------------
        # EXPERIMENT KPI CARDS
        # --------------------------------------------------------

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


        # --------------------------------------------------------
        # CONTROL VERSUS FREE DELIVERY
        # --------------------------------------------------------

        st.markdown(
            "#### Control versus free delivery"
        )

        group_display = experiment.copy()

        group_display["Group"] = (
            group_display["experiment_group"].map(
                {
                    "control": "Control",
                    "free_delivery": "Free delivery",
                }
            )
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

            fig.update_layout(
                showlegend=False
            )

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

            margin_long["margin_type"] = (
                margin_long["margin_type"].map(
                    {
                        "variable_cm_per_assigned_user": "Variable CM",
                        "fully_loaded_cm_per_assigned_user": "Fully loaded CM",
                    }
                )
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


        # --------------------------------------------------------
        # WEEKLY NIGHT ORDER FREQUENCY
        # --------------------------------------------------------

        st.markdown(
            "#### Weekly night-order frequency"
        )

        weekly_display = weekly.copy()

        weekly_display["Group"] = (
            weekly_display["experiment_group"].map(
                {
                    "control": "Control",
                    "free_delivery": "Free delivery",
                }
            )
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


        # --------------------------------------------------------
        # TREATMENT EFFECT BY WEEK
        # --------------------------------------------------------

        st.markdown(
            "#### Treatment effect by week"
        )

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=weekly_effects["week_index"],
                y=weekly_effects["frequency_difference"],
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
                        weekly_effects["ci95_upper"]
                        - weekly_effects["frequency_difference"]
                    ),
                    arrayminus=(
                        weekly_effects["frequency_difference"]
                        - weekly_effects["ci95_lower"]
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
            weekly_effects["significant_holm"].sum()
        )

        st.caption(
            f"{sig_weeks} of 8 weekly comparisons remain "
            "significant after Holm correction. The estimated "
            "frequency advantage approaches zero by week 8."
        )


        # --------------------------------------------------------
        # STATISTICAL EVIDENCE
        # --------------------------------------------------------

        st.markdown(
            "#### Statistical evidence"
        )

        effect_display = effect_estimates.copy()

        effect_display["metric"] = (
            effect_display["metric"].replace(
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
        )


        # --------------------------------------------------------
        # METRIC UNITS
        # --------------------------------------------------------

        unit_map = {
            "Night conversion": "Percentage points",
            "Night orders per user": "Orders / assigned user",
            "Variable CM per assigned user": "₹ / assigned user",
            "Fully loaded CM per assigned user": "₹ / assigned user",
            "Night average order value": "₹ / order",
        }

        effect_display["Unit"] = (
            effect_display["metric"].map(unit_map)
        )


        if effect_display["Unit"].isna().any():

            st.error(
                "An experiment metric is missing its unit definition."
            )
            st.stop()


        # --------------------------------------------------------
        # RENAME COLUMNS
        # --------------------------------------------------------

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


        # --------------------------------------------------------
        # UNIT-AWARE NUMERIC PRECISION
        # --------------------------------------------------------

        effect_display["Difference"] = (
            effect_display.apply(
                lambda row: format_signed(
                    row["Difference"],
                    precision_for_unit(row["Unit"])
                ),
                axis=1,
            )
        )


        effect_display["95% CI"] = (
            effect_display.apply(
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
        )


        # --------------------------------------------------------
        # COMPACT STATISTICAL TABLE
        # --------------------------------------------------------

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


        # --------------------------------------------------------
        # EXPANDABLE STATISTICAL METHODS
        # --------------------------------------------------------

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


        # --------------------------------------------------------
        # BUSINESS INTERPRETATION
        # --------------------------------------------------------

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


# ================================================================
# TAB 4: METHODOLOGY
# ================================================================

with methodology_tab:

    st.subheader(
        "Definitions and analytical guardrails"
    )


    # ------------------------------------------------------------
    # BUSINESS DEFINITIONS
    # ------------------------------------------------------------

    st.markdown("#### Business definitions")

    definitions = [
        (
            "Night order",
            "Order placed from 00:00 to before 04:00 IST."
        ),
        (
            "Launch date",
            "28 September 2026, 00:00 IST."
        ),
        (
            "Net GMV",
            "Gross merchandise value less linked refunds."
        ),
        (
            "Net revenue",
            "22% × (GMV after refunds − discounts) + delivery fees."
        ),
        (
            "Variable contribution margin",
            "Net revenue − rider cost − packaging cost."
        ),
        (
            "Fully loaded night contribution margin",
            "Variable contribution margin − allocated night-store cost."
        ),
        (
            "Night repeat rate",
            "Share of customers with at least two delivered night orders "
            "among customers with at least one night order."
        ),
        (
            "Experiment primary outcome",
            "Delivered night orders per assigned user, retaining zero-order users."
        ),
    ]

    for metric, definition in definitions:

        st.markdown(f"**{metric}**")
        st.write(definition)


    # ------------------------------------------------------------
    # INTERPRETATION NOTES
    # ------------------------------------------------------------

    st.markdown(
        "#### Important interpretation notes"
    )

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


    # ------------------------------------------------------------
    # DATA LINEAGE
    # ------------------------------------------------------------

    st.markdown("#### Data lineage")

    st.code(
        """
Raw CSV files
    ↓
Data cleaning and validation
    ↓
Local DuckDB analytical database
    ↓
SQL analytics and experiment analysis
    ↓
Privacy-safe aggregate CSV exports
    ↓
Public Streamlit dashboard
        """.strip(),
        language="text",
    )

    st.caption(
        "Dashboard source: committed aggregate CSV exports. "
        "The full DuckDB database and raw customer-level datasets "
        "remain local and are not published."
    )


# ================================================================
# FOOTER
# ================================================================

st.divider()

st.caption(
    "ZIPPTO NIGHT OWL  |  Built with Streamlit, DuckDB, Pandas and Plotly  |  "
    "Decision support, not a substitute for financial review"
)
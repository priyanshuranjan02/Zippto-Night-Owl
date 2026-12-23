import numpy as np
import pandas as pd
import pytest

from src.experiment_analysis import (
    CONTROL,
    TREATMENT,
    build_adjusted_sensitivity,
    build_weekly_analysis
)


def make_user_data(n_per_group=120, seed=42):
    rng = np.random.default_rng(seed)

    n = n_per_group * 2

    treatment = np.repeat([0, 1], n_per_group)

    groups = np.where(
        treatment == 1,
        TREATMENT,
        CONTROL
    )

    city = rng.choice(
        ["Bengaluru", "Mumbai", "Hyderabad", "Gurugram"],
        size=n
    )

    signup_age = rng.normal(250, 30, n)
    pre_orders = rng.poisson(3, n)
    pre_gmv = rng.gamma(4, 500, n)

    night_orders = rng.poisson(
        0.60 + 0.10 * treatment
    )

    variable_margin = (
        38 - 12.7 * treatment
        + rng.normal(0, 12, n)
    )

    fully_loaded_margin = (
        variable_margin - 45
        + rng.normal(0, 3, n)
    )

    return pd.DataFrame({
        "customer_id": [f"C{i:05d}" for i in range(n)],
        "experiment_group": groups,
        "city": city,
        "signup_age_days": signup_age,
        "pre_orders": pre_orders,
        "pre_gmv": pre_gmv,
        "night_orders": night_orders,
        "night_converted": night_orders > 0,
        "variable_contribution_margin": variable_margin,
        "fully_loaded_contribution_margin": fully_loaded_margin
    })


def make_weekly_data(n_per_group=60, seed=42):
    rng = np.random.default_rng(seed)

    rows = []

    for group in [CONTROL, TREATMENT]:
        for user in range(n_per_group):
            customer_id = f"{group}_{user:04d}"

            for week in range(1, 9):
                treatment_effect = (
                    0.04 * max(0, 1 - (week - 1) / 7)
                    if group == TREATMENT
                    else 0
                )

                orders = rng.poisson(
                    0.08 + treatment_effect
                )

                rows.append({
                    "customer_id": customer_id,
                    "experiment_group": group,
                    "week_index": week,
                    "night_orders": orders
                })

    return pd.DataFrame(rows)


def test_adjusted_sensitivity_returns_four_metrics():
    users = make_user_data()

    result = build_adjusted_sensitivity(users)

    expected_metrics = {
        "night_orders_per_user",
        "night_conversion",
        "variable_cm_per_assigned_user",
        "fully_loaded_cm_per_assigned_user"
    }

    assert set(result["metric"]) == expected_metrics
    assert result["observations"].eq(len(users)).all()


def test_adjusted_sensitivity_has_valid_confidence_intervals():
    users = make_user_data()

    result = build_adjusted_sensitivity(users)

    assert np.isfinite(
        result["adjusted_difference"]
    ).all()

    assert (
        result["adjusted_ci95_lower"]
        <= result["adjusted_difference"]
    ).all()

    assert (
        result["adjusted_ci95_upper"]
        >= result["adjusted_difference"]
    ).all()

    assert result["adjusted_p_value"].between(0, 1).all()


def test_adjusted_sensitivity_rejects_missing_columns():
    users = make_user_data().drop(
        columns=["pre_gmv"]
    )

    with pytest.raises(
        ValueError,
        match="Missing sensitivity analysis columns"
    ):
        build_adjusted_sensitivity(users)


def test_weekly_analysis_returns_eight_weeks():
    weekly = make_weekly_data()

    summary, effects, model_summary, novelty = (
        build_weekly_analysis(weekly)
    )

    assert len(effects) == 8
    assert len(summary) == 16

    assert effects["week_index"].tolist() == list(range(1, 9))

    assert "p_value_holm" in effects.columns
    assert "significant_holm" in effects.columns

    assert effects["p_value_holm"].between(0, 1).all()


def test_weekly_analysis_returns_valid_novelty_model():
    weekly = make_weekly_data()

    _, effects, model_summary, novelty = (
        build_weekly_analysis(weekly)
    )

    assert np.isfinite(
        novelty["linear_interaction_coefficient"]
    )

    assert 0 <= novelty["linear_interaction_p_value"] <= 1

    assert 0 <= novelty["categorical_week_joint_p_value"] <= 1

    assert "CATEGORICAL WEEK FIXED-EFFECTS MODEL" in model_summary

    assert len(effects) == 8


def test_weekly_panel_has_unique_user_week_pairs():
    weekly = make_weekly_data()

    assert not weekly.duplicated(
        ["customer_id", "week_index"]
    ).any()

    assert weekly.groupby("customer_id").size().eq(8).all()
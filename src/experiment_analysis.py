import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from scipy import stats
from scipy.stats import chi2_contingency
from statsmodels.stats.multitest import multipletests


BOOTSTRAP_ITERATIONS = 5000
PERMUTATION_ITERATIONS = 5000
RANDOM_SEED = 42

CONTROL = "control"
TREATMENT = "free_delivery"


def welch_test(treatment, control):
    treatment = np.asarray(treatment, dtype=float)
    control = np.asarray(control, dtype=float)

    test = stats.ttest_ind(
        treatment,
        control,
        equal_var=False
    )

    difference = treatment.mean() - control.mean()

    treatment_var = treatment.var(ddof=1)
    control_var = control.var(ddof=1)

    se = np.sqrt(
        treatment_var / len(treatment)
        + control_var / len(control)
    )

    df_num = (
        treatment_var / len(treatment)
        + control_var / len(control)
    ) ** 2

    df_den = (
        (treatment_var / len(treatment)) ** 2
        / (len(treatment) - 1)
        +
        (control_var / len(control)) ** 2
        / (len(control) - 1)
    )

    degrees_of_freedom = df_num / df_den

    critical_value = stats.t.ppf(
        0.975,
        degrees_of_freedom
    )

    return {
        "difference": difference,
        "ci_lower": difference - critical_value * se,
        "ci_upper": difference + critical_value * se,
        "p_value": float(test.pvalue),
        "standard_error": se
    }


def bootstrap_mean_difference(
    treatment,
    control,
    iterations=BOOTSTRAP_ITERATIONS,
    seed=RANDOM_SEED
):
    rng = np.random.default_rng(seed)

    treatment = np.asarray(treatment, dtype=float)
    control = np.asarray(control, dtype=float)

    differences = np.empty(iterations)

    for i in range(iterations):
        t_sample = rng.choice(
            treatment,
            size=len(treatment),
            replace=True
        )

        c_sample = rng.choice(
            control,
            size=len(control),
            replace=True
        )

        differences[i] = (
            t_sample.mean() - c_sample.mean()
        )

    return np.quantile(
        differences,
        [0.025, 0.975]
    )


def bootstrap_ratio_difference(
    treatment_gmv,
    treatment_orders,
    control_gmv,
    control_orders,
    iterations=BOOTSTRAP_ITERATIONS,
    seed=RANDOM_SEED
):
    rng = np.random.default_rng(seed)

    treatment_gmv = np.asarray(treatment_gmv, dtype=float)
    treatment_orders = np.asarray(treatment_orders, dtype=float)

    control_gmv = np.asarray(control_gmv, dtype=float)
    control_orders = np.asarray(control_orders, dtype=float)

    differences = []

    for _ in range(iterations):
        ti = rng.integers(
            0, len(treatment_gmv), len(treatment_gmv)
        )

        ci = rng.integers(
            0, len(control_gmv), len(control_gmv)
        )

        t_orders = treatment_orders[ti].sum()
        c_orders = control_orders[ci].sum()

        if t_orders == 0 or c_orders == 0:
            continue

        t_aov = treatment_gmv[ti].sum() / t_orders
        c_aov = control_gmv[ci].sum() / c_orders

        differences.append(t_aov - c_aov)

    if len(differences) < iterations * 0.95:
        raise RuntimeError("Too many invalid AOV bootstrap samples")

    return np.quantile(
        differences,
        [0.025, 0.975]
    )


def permutation_aov_test(
    treatment_gmv,
    treatment_orders,
    control_gmv,
    control_orders,
    iterations=PERMUTATION_ITERATIONS,
    seed=RANDOM_SEED
):
    rng = np.random.default_rng(seed)

    pooled_gmv = np.concatenate([
        treatment_gmv,
        control_gmv
    ])

    pooled_orders = np.concatenate([
        treatment_orders,
        control_orders
    ])

    treatment_size = len(treatment_gmv)

    observed = (
        treatment_gmv.sum() / treatment_orders.sum()
        -
        control_gmv.sum() / control_orders.sum()
    )

    extreme = 0

    for _ in range(iterations):
        indices = rng.permutation(len(pooled_gmv))

        ti = indices[:treatment_size]
        ci = indices[treatment_size:]

        t_count = pooled_orders[ti].sum()
        c_count = pooled_orders[ci].sum()

        if t_count == 0 or c_count == 0:
            continue

        difference = (
            pooled_gmv[ti].sum() / t_count
            -
            pooled_gmv[ci].sum() / c_count
        )

        if abs(difference) >= abs(observed):
            extreme += 1

    return (extreme + 1) / (iterations + 1)


def wilson_interval(successes, total):
    z = stats.norm.ppf(0.975)

    p = successes / total

    denominator = 1 + z**2 / total

    centre = (
        p + z**2 / (2 * total)
    ) / denominator

    margin = (
        z * np.sqrt(
            p * (1 - p) / total
            + z**2 / (4 * total**2)
        )
    ) / denominator

    return centre - margin, centre + margin


def newcombe_difference_interval(
    treatment_successes,
    treatment_total,
    control_successes,
    control_total
):
    p_t = treatment_successes / treatment_total
    p_c = control_successes / control_total

    t_low, t_high = wilson_interval(
        treatment_successes,
        treatment_total
    )

    c_low, c_high = wilson_interval(
        control_successes,
        control_total
    )

    difference = p_t - p_c

    lower = difference - np.sqrt(
        (p_t - t_low)**2
        + (c_high - p_c)**2
    )

    upper = difference + np.sqrt(
        (t_high - p_t)**2
        + (p_c - c_low)**2
    )

    return lower, upper


def numeric_balance(treatment, control):
    t = np.asarray(treatment, dtype=float)
    c = np.asarray(control, dtype=float)

    test = welch_test(t, c)

    pooled_sd = np.sqrt(
        (
            t.var(ddof=1)
            + c.var(ddof=1)
        ) / 2
    )

    smd = (
        (t.mean() - c.mean()) / pooled_sd
        if pooled_sd > 0 else 0.0
    )

    return {
        "control_mean": c.mean(),
        "treatment_mean": t.mean(),
        "difference": t.mean() - c.mean(),
        "smd": smd,
        "p_value": test["p_value"]
    }


def categorical_balance(data, column):
    table = pd.crosstab(
        data["experiment_group"],
        data[column]
    )

    if table.shape[0] != 2 or table.shape[1] < 2:
        raise ValueError(
            f"Insufficient categories for {column}"
        )

    statistic, p_value, _, _ = chi2_contingency(
        table
    )

    control = table.loc[CONTROL] / table.loc[CONTROL].sum()
    treatment = (
        table.loc[TREATMENT]
        / table.loc[TREATMENT].sum()
    )

    pooled = (control + treatment) / 2

    denominator = np.sqrt(
        pooled * (1 - pooled)
    )

    smds = (
        (treatment - control)
        / denominator.replace(0, np.nan)
    ).fillna(0)

    return {
        "variable": column,
        "chi_square": statistic,
        "p_value": p_value,
        "max_absolute_smd": smds.abs().max()
    }


def build_group_summary(users):
    rows = []

    for group in [CONTROL, TREATMENT]:
        df = users[
            users["experiment_group"] == group
        ].copy()

        total_orders = df["night_orders"].sum()
        total_gmv = df["night_gmv"].sum()
        total_margin = df[
            "night_contribution_margin"
        ].sum()

        rows.append({
            "experiment_group": group,
            "assigned_users": len(df),
            "night_buyers": int(df["night_converted"].sum()),
            "conversion_pct": (
                df["night_converted"].mean() * 100
            ),
            "night_orders": int(total_orders),
            "orders_per_assigned_user": (
                df["night_orders"].mean()
            ),
            "night_aov": (
                total_gmv / total_orders
                if total_orders else np.nan
            ),
            "total_night_gmv": total_gmv,
            "total_contribution_margin": total_margin,
            "cm_per_assigned_user": (
                df["night_contribution_margin"].mean()
            ),
            "cm_per_night_order": (
                total_margin / total_orders
                if total_orders else np.nan
            ),
            "delivery_fee_per_assigned_user": (
                df["delivery_fee_total"].mean()
            )
        })

    return pd.DataFrame(rows)



def build_effect_estimates(users):
    control = users[
        users["experiment_group"] == CONTROL
    ].copy()

    treatment = users[
        users["experiment_group"] == TREATMENT
    ].copy()

    if control.empty or treatment.empty:
        raise ValueError("Both experiment groups must contain users")

    rows = []

    control_buyers = int(control["night_converted"].sum())
    treatment_buyers = int(treatment["night_converted"].sum())

    conversion_difference = (
        treatment["night_converted"].mean()
        - control["night_converted"].mean()
    )

    conversion_ci = newcombe_difference_interval(
        treatment_buyers,
        len(treatment),
        control_buyers,
        len(control)
    )

    pooled_conversion = (
        treatment_buyers + control_buyers
    ) / (
        len(treatment) + len(control)
    )

    conversion_se = np.sqrt(
        pooled_conversion
        * (1 - pooled_conversion)
        * (
            1 / len(treatment)
            + 1 / len(control)
        )
    )

    conversion_z = conversion_difference / conversion_se

    conversion_p = 2 * stats.norm.sf(
        abs(conversion_z)
    )

    rows.append({
        "metric": "night_conversion",
        "control_value": control["night_converted"].mean() * 100,
        "treatment_value": treatment["night_converted"].mean() * 100,
        "difference": conversion_difference * 100,
        "ci95_lower": conversion_ci[0] * 100,
        "ci95_upper": conversion_ci[1] * 100,
        "p_value": conversion_p,
        "method": "Two-proportion z-test; Newcombe CI"
    })

    user_level_metrics = [
        (
            "night_orders",
            "night_orders_per_user",
            "Welch test; user-level bootstrap CI"
        ),
        (
            "variable_contribution_margin",
            "variable_cm_per_assigned_user",
            "Welch test; user-level bootstrap CI"
        ),
        (
            "fully_loaded_contribution_margin",
            "fully_loaded_cm_per_assigned_user",
            "Accounting allocation comparison; user-level bootstrap CI"
        )
    ]

    for metric, name, method in user_level_metrics:
        result = welch_test(
            treatment[metric],
            control[metric]
        )

        ci = bootstrap_mean_difference(
            treatment[metric],
            control[metric],
            iterations=BOOTSTRAP_ITERATIONS,
            seed=RANDOM_SEED + len(rows)
        )

        rows.append({
            "metric": name,
            "control_value": control[metric].mean(),
            "treatment_value": treatment[metric].mean(),
            "difference": result["difference"],
            "ci95_lower": ci[0],
            "ci95_upper": ci[1],
            "p_value": result["p_value"],
            "method": method
        })

    aov_ci = bootstrap_ratio_difference(
        treatment["night_gmv"],
        treatment["night_orders"],
        control["night_gmv"],
        control["night_orders"],
        iterations=BOOTSTRAP_ITERATIONS,
        seed=RANDOM_SEED + 100
    )

    aov_p = permutation_aov_test(
        treatment["night_gmv"].to_numpy(),
        treatment["night_orders"].to_numpy(),
        control["night_gmv"].to_numpy(),
        control["night_orders"].to_numpy(),
        iterations=PERMUTATION_ITERATIONS,
        seed=RANDOM_SEED + 200
    )

    control_orders = control["night_orders"].sum()
    treatment_orders = treatment["night_orders"].sum()

    if control_orders <= 0 or treatment_orders <= 0:
        raise ValueError("AOV cannot be calculated for an empty order group")

    control_aov = (
        control["night_gmv"].sum() / control_orders
    )

    treatment_aov = (
        treatment["night_gmv"].sum() / treatment_orders
    )

    rows.append({
        "metric": "night_order_aov",
        "control_value": control_aov,
        "treatment_value": treatment_aov,
        "difference": treatment_aov - control_aov,
        "ci95_lower": aov_ci[0],
        "ci95_upper": aov_ci[1],
        "p_value": aov_p,
        "method": "User-cluster bootstrap CI; permutation test"
    })

    return pd.DataFrame(rows)



def build_adjusted_sensitivity(users):
    required = [
        "experiment_group",
        "city",
        "signup_age_days",
        "pre_orders",
        "pre_gmv",
        "night_orders",
        "night_converted",
        "variable_contribution_margin",
        "fully_loaded_contribution_margin"
    ]

    missing = set(required) - set(users.columns)

    if missing:
        raise ValueError(
            f"Missing sensitivity analysis columns: {sorted(missing)}"
        )

    data = users[required].copy()

    if data[required].isna().any().any():
        raise ValueError(
            "Missing values detected in sensitivity analysis data"
        )

    if set(data["experiment_group"].unique()) != {
        CONTROL, TREATMENT
    }:
        raise ValueError("Both experiment groups are required")

    data["treatment"] = (
        data["experiment_group"] == TREATMENT
    ).astype(int)

    data["night_converted_binary"] = (
        data["night_converted"].astype(int)
    )

    covariates = [
        "signup_age_days",
        "pre_orders",
        "pre_gmv"
    ]

    for column in covariates:
        data[column] = pd.to_numeric(
            data[column],
            errors="raise"
        )

        standard_deviation = data[column].std(ddof=0)

        if standard_deviation <= 0:
            raise ValueError(
                f"{column} has no variation"
            )

        data[f"{column}_z"] = (
            data[column] - data[column].mean()
        ) / standard_deviation

    adjusted_metrics = [
        (
            "night_orders",
            "night_orders_per_user",
            1
        ),
        (
            "night_converted_binary",
            "night_conversion",
            100
        ),
        (
            "variable_contribution_margin",
            "variable_cm_per_assigned_user",
            1
        ),
        (
            "fully_loaded_contribution_margin",
            "fully_loaded_cm_per_assigned_user",
            1
        )
    ]

    rows = []

    for outcome, name, scale in adjusted_metrics:
        formula = (
            f"{outcome} ~ treatment + C(city) "
            "+ signup_age_days_z "
            "+ pre_orders_z "
            "+ pre_gmv_z"
        )

        model = smf.ols(
            formula,
            data=data
        ).fit(cov_type="HC3")

        ci = model.conf_int().loc["treatment"]

        control_mean = data.loc[
            data["treatment"] == 0, outcome
        ].mean()

        treatment_mean = data.loc[
            data["treatment"] == 1, outcome
        ].mean()

        rows.append({
            "metric": name,
            "control_unadjusted": control_mean * scale,
            "treatment_unadjusted": treatment_mean * scale,
            "unadjusted_difference": (
                treatment_mean - control_mean
            ) * scale,
            "adjusted_difference": (
                model.params["treatment"] * scale
            ),
            "adjusted_ci95_lower": ci.iloc[0] * scale,
            "adjusted_ci95_upper": ci.iloc[1] * scale,
            "adjusted_p_value": model.pvalues["treatment"],
            "observations": int(model.nobs),
            "method": "OLS with HC3 robust standard errors"
        })

    return pd.DataFrame(rows)


def build_randomization_balance(baseline):
    numeric_columns = [
        "signup_age_days",
        "pre_orders",
        "pre_gmv"
    ]

    numeric_rows = []

    for column in numeric_columns:
        t = baseline.loc[
            baseline["experiment_group"] == TREATMENT,
            column
        ]

        c = baseline.loc[
            baseline["experiment_group"] == CONTROL,
            column
        ]

        result = numeric_balance(t, c)

        numeric_rows.append({
            "variable": column,
            **result
        })

    categorical_rows = []

    baseline = baseline.copy()

    baseline["signup_month"] = (
        pd.to_datetime(baseline["signup_date"])
        .dt.to_period("M")
        .astype(str)
    )

    for column in ["city", "signup_month"]:
        categorical_rows.append(
            categorical_balance(baseline, column)
        )

    return (
        pd.DataFrame(numeric_rows),
        pd.DataFrame(categorical_rows)
    )



def build_weekly_analysis(weekly):
    weekly = weekly.copy()

    weekly["treatment"] = (
        weekly["experiment_group"] == TREATMENT
    ).astype(int)

    grouped = (
        weekly.groupby(
            ["week_index", "experiment_group"]
        )
        .agg(
            assigned_users=("customer_id", "nunique"),
            night_orders=("night_orders", "sum"),
            orders_per_user=("night_orders", "mean"),
            conversion_pct=(
                "night_orders",
                lambda x: 100 * (x > 0).mean()
            )
        )
        .reset_index()
    )

    rows = []

    for week in sorted(grouped["week_index"].unique()):
        week_data = weekly[
            weekly["week_index"] == week
        ]

        control = week_data.loc[
            week_data["experiment_group"] == CONTROL,
            "night_orders"
        ].to_numpy()

        treatment = week_data.loc[
            week_data["experiment_group"] == TREATMENT,
            "night_orders"
        ].to_numpy()

        result = welch_test(treatment, control)

        rows.append({
            "week_index": int(week),
            "control_orders_per_user": control.mean(),
            "treatment_orders_per_user": treatment.mean(),
            "frequency_difference": result["difference"],
            "ci95_lower": result["ci_lower"],
            "ci95_upper": result["ci_upper"],
            "p_value": result["p_value"]
        })

    weekly_results = pd.DataFrame(rows)

    adjusted = multipletests(
        weekly_results["p_value"],
        alpha=0.05,
        method="holm"
    )

    weekly_results["p_value_holm"] = adjusted[1]
    weekly_results["significant_holm"] = adjusted[0]

    linear_model = smf.ols(
        "night_orders ~ treatment * week_index",
        data=weekly
    ).fit(
        cov_type="cluster",
        cov_kwds={
            "groups": weekly["customer_id"]
        }
    )

    categorical_model = smf.ols(
        "night_orders ~ treatment * C(week_index)",
        data=weekly
    ).fit(
        cov_type="cluster",
        cov_kwds={
            "groups": weekly["customer_id"]
        }
    )

    interaction_terms = [
        name
        for name in categorical_model.params.index
        if name.startswith("treatment:C(week_index)[T.")
    ]

    if not interaction_terms:
        raise ValueError("Categorical treatment interactions missing")

    restriction = np.zeros(
        (len(interaction_terms), len(categorical_model.params))
    )

    parameter_names = list(categorical_model.params.index)

    for i, term in enumerate(interaction_terms):
        restriction[i, parameter_names.index(term)] = 1

    categorical_test = categorical_model.wald_test(
        restriction,
        scalar=True
    )

    linear_interaction = "treatment:week_index"

    novelty = {
        "linear_interaction_coefficient": float(
            linear_model.params[linear_interaction]
        ),
        "linear_interaction_p_value": float(
            linear_model.pvalues[linear_interaction]
        ),
        "categorical_week_joint_statistic": float(
            np.asarray(categorical_test.statistic).squeeze()
        ),
        "categorical_week_joint_p_value": float(
            np.asarray(categorical_test.pvalue).squeeze()
        ),
        "categorical_interaction_terms": len(interaction_terms),
        "weekly_tests_significant_after_holm": int(
            weekly_results["significant_holm"].sum()
        ),
        "weekly_tests_total": len(weekly_results)
    }

    model_summary = (
        "LINEAR WEEK TREND MODEL\n\n"
        + linear_model.summary().as_text()
        + "\n\nCATEGORICAL WEEK FIXED-EFFECTS MODEL\n\n"
        + categorical_model.summary().as_text()
    )

    return (
        grouped,
        weekly_results,
        model_summary,
        novelty
    )


def main():
    root = Path(__file__).resolve().parents[1]

    database_path = (
        root / "data" / "processed" / "zippto_analytics.duckdb"
    )

    output_dir = (
        root / "reports" / "experiment_analysis"
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    if not database_path.is_file():
        raise FileNotFoundError(database_path)

    with duckdb.connect(
        str(database_path),
        read_only=True
    ) as con:

        con.execute("SET TimeZone = 'Asia/Kolkata'")

        users = con.execute(
            "SELECT * FROM v_experiment_user_metrics"
        ).fetchdf()

        margin_components = con.execute(
            "SELECT * FROM v_experiment_user_margin_components"
        ).fetchdf()

        baseline = con.execute(
            "SELECT * FROM v_experiment_randomization_base"
        ).fetchdf()

        weekly = con.execute(
            "SELECT * FROM v_experiment_user_week"
        ).fetchdf()

    if users["customer_id"].duplicated().any():
        raise ValueError("Experiment users are not unique")

    if margin_components["customer_id"].duplicated().any():
        raise ValueError("Margin component users are not unique")

    if len(users) != 42000:
        raise ValueError(
            f"Expected 42,000 assigned users, got {len(users)}"
        )

    if len(margin_components) != 42000:
        raise ValueError(
            f"Expected 42,000 margin records, got {len(margin_components)}"
        )

    if len(baseline) != 42000:
        raise ValueError(
            f"Expected 42,000 baseline records, got {len(baseline)}"
        )

    expected_groups = {CONTROL, TREATMENT}

    if set(users["experiment_group"].unique()) != expected_groups:
        raise ValueError("Unexpected experiment group labels")

    margin_columns = [
        "customer_id",
        "variable_contribution_margin",
        "fully_loaded_contribution_margin",
        "allocated_store_cost"
    ]

    users = users.merge(
        margin_components[margin_columns],
        on="customer_id",
        how="left",
        validate="one_to_one",
        indicator=True
    )

    if not users["_merge"].eq("both").all():
        raise ValueError(
            "Some assigned users have no matching margin records"
        )

    users = users.drop(columns="_merge")

    required_margin_columns = [
        "variable_contribution_margin",
        "fully_loaded_contribution_margin",
        "allocated_store_cost"
    ]

    if users[required_margin_columns].isna().any().any():
        raise ValueError("Missing experiment margin components")

    if len(weekly) != 336000:
        raise ValueError(
            f"Expected 336,000 user-week rows, got {len(weekly)}"
        )

    weekly_counts = weekly.groupby("customer_id").size()

    if len(weekly_counts) != 42000:
        raise ValueError("Weekly panel does not contain all assigned users")

    if not weekly_counts.eq(8).all():
        raise ValueError("Each user must have exactly eight weeks")

    if set(weekly["week_index"].unique()) != set(range(1, 9)):
        raise ValueError("Unexpected experiment week indices")

    baseline_features = baseline[
        [
            "customer_id",
            "experiment_group",
            "city",
            "signup_age_days",
            "pre_orders",
            "pre_gmv"
        ]
    ].rename(
        columns={
            "experiment_group": "baseline_experiment_group",
            "city": "city"
        }
    )
    
    users = users.merge(
        baseline_features,
        on="customer_id",
        how="left",
        validate="one_to_one",
        indicator=True
    )
    
    if not users["_merge"].eq("both").all():
        raise ValueError("Baseline characteristics missing for users")
    
    if not users["experiment_group"].eq(
        users["baseline_experiment_group"]
    ).all():
        raise ValueError("Experiment group mismatch in baseline data")
    
    users = users.drop(
        columns=["_merge", "baseline_experiment_group"]
    )
    
    group_summary = build_group_summary(users)
    
    effects = build_effect_estimates(users)
    
    adjusted_sensitivity = build_adjusted_sensitivity(users)
    
    numeric_balance, categorical_balance = (
        build_randomization_balance(baseline)
    )

    weekly_summary, weekly_effects, model_summary, novelty = (
        build_weekly_analysis(weekly)
    )

    outputs = {
        "group_summary.csv": group_summary,
        "effect_estimates.csv": effects,
        "adjusted_sensitivity.csv": adjusted_sensitivity,
        "numeric_balance.csv": numeric_balance,
        "categorical_balance.csv": categorical_balance,
        "weekly_group_summary.csv": weekly_summary,
        "weekly_effects.csv": weekly_effects
    }

    for filename, dataframe in outputs.items():
        dataframe.to_csv(
            output_dir / filename,
            index=False
        )

    (output_dir / "novelty_model.txt").write_text(
        model_summary,
        encoding="utf-8"
    )

    summary = {
        "assigned_users": len(users),
        "control_users": int(
            (users["experiment_group"] == CONTROL).sum()
        ),
        "free_delivery_users": int(
            (users["experiment_group"] == TREATMENT).sum()
        ),
        "weekly_panel_rows": len(weekly),
        "bootstrap_iterations": BOOTSTRAP_ITERATIONS,
        "permutation_iterations": PERMUTATION_ITERATIONS,
        "novelty_analysis": novelty
    }

    (output_dir / "experiment_summary.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\nEXPERIMENT GROUP SUMMARY")
    print(group_summary.round(4).to_string(index=False))

    print("\nTREATMENT EFFECT ESTIMATES")
    print(effects.round(6).to_string(index=False))

    print("\nNUMERIC RANDOMIZATION BALANCE")
    print(numeric_balance.round(6).to_string(index=False))

    print("\nCATEGORICAL RANDOMIZATION BALANCE")
    print(categorical_balance.round(6).to_string(index=False))

    print("\nWEEKLY EXPERIMENT EFFECTS")
    print(weekly_effects.round(6).to_string(index=False))

    print("\nNOVELTY EFFECT MODEL")
    print(json.dumps(novelty, indent=4))

    print("\nRESULTS SAVED TO:")
    print(output_dir)

    print("\nBASELINE-ADJUSTED SENSITIVITY ANALYSIS")
    print(adjusted_sensitivity.round(6).to_string(index=False))


if __name__ == "__main__":
    main()
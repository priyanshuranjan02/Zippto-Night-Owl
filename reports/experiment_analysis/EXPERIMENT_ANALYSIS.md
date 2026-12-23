# Zippto Night Owl – Experiment Analysis

## Free Delivery vs Control

### 1. Executive Summary

Zippto conducted a randomized free-delivery experiment among 42,000 assigned customers to evaluate whether waiving delivery fees increases midnight-to-4 AM ordering behaviour.

The treatment group demonstrated a 14.85% increase in night orders per assigned user. However, the experiment did not demonstrate a statistically significant improvement in night conversion or average order value.

Variable contribution margin decreased by ₹12.73 per assigned user in the free-delivery group. The observed treatment advantage in ordering frequency also diminished across the eight-week observation period.

**Preliminary conclusion:** Free delivery increases night-order frequency but does not generate sufficient incremental contribution under the observed cost structure.

### 2. Experiment Design

- Control group: 20,902 assigned customers.
- Free-delivery group: 21,098 assigned customers.
- Total assigned customers: 42,000.
- Experiment duration: Eight weeks.
- Assignment date: September 28, 2026.
- Primary outcome: Night orders per assigned user.

All assigned customers were retained in the analysis, including customers who placed zero night orders.

### 3. Randomization Balance

Baseline characteristics were compared between treatment and control.

| Variable | P-value | Maximum absolute SMD |
|---|---:|---:|
| City distribution | 0.4925 | 0.0129 |
| Signup-month distribution | 0.0892 | 0.0207 |
| Previous orders | 0.8257 | 0.0021 |
| Previous GMV | 0.5337 | 0.0061 |
| Signup age | 0.0088 | 0.0256 |

Although signup age shows a statistically significant difference, its standardized difference is small.

The experiment groups are therefore broadly comparable on the measured baseline characteristics. The signup-age imbalance is addressed through adjusted sensitivity analysis.

### 4. Primary Experiment Results

| Metric | Control | Free Delivery | Difference |
|---|---:|---:|---:|
| Assigned users | 20,902 | 21,098 | — |
| Night buyers | 4,426 | 4,542 | — |
| Conversion | 21.18% | 21.53% | +0.35 pp |
| Night orders | 13,589 | 15,754 | +2,165 |
| Orders per assigned user | 0.6501 | 0.7467 | +0.09658 |
| Night AOV | ₹474.54 | ₹475.54 | +₹0.99 |

### 5. Statistical Significance

| Outcome | Effect | 95% Confidence Interval | P-value |
|---|---:|---:|---:|
| Night conversion | +0.353 pp | −0.431 to +1.137 pp | 0.3773 |
| Orders per assigned user | +0.09658 | +0.06735 to +0.12600 | Less than 0.001 |
| Night AOV | +₹0.99 | −₹4.21 to +₹6.18 | 0.7101 |

Free delivery produces a statistically significant increase in night-order frequency, but not in conversion or AOV.

### 6. Contribution Margin Analysis

Variable contribution margin is calculated as:

Net revenue minus rider cost minus packaging cost.

Net revenue follows the dataset's financial definition:

22% × (GMV after refunds − discounts) + delivery fees.

| Metric per assigned user | Control | Free Delivery |
|---|---:|---:|
| Variable contribution margin | ₹38.44 | ₹25.71 |
| Allocated night-store cost | ₹45.70 | ₹52.40 |
| Fully loaded contribution margin | −₹7.26 | −₹26.69 |

| Margin outcome | Treatment effect | 95% Confidence Interval |
|---|---:|---:|
| Variable contribution margin | −₹12.73 | −₹14.39 to −₹11.11 |
| Fully loaded contribution margin | −₹19.43 | −₹20.79 to −₹18.03 |

Both differences are negative.

Variable contribution margin is the primary incremental profitability measure. Fully loaded contribution margin is an accounting comparison that includes allocated shared night-store costs; it should not be interpreted as a separate causal estimate of incremental fixed costs.

### 7. Weekly Novelty Analysis

The treatment-control difference in night orders per assigned user declines throughout the experiment.

| Week | Control | Free Delivery | Difference |
|---|---:|---:|---:|
| 1 | 0.07937 | 0.10840 | 0.02903 |
| 2 | 0.07889 | 0.10034 | 0.02145 |
| 3 | 0.08511 | 0.09536 | 0.01025 |
| 4 | 0.07904 | 0.09044 | 0.01140 |
| 5 | 0.08014 | 0.08830 | 0.00817 |
| 6 | 0.08148 | 0.09167 | 0.01019 |
| 7 | 0.08186 | 0.08797 | 0.00611 |
| 8 | 0.08425 | 0.08423 | −0.00002 |

Holm correction was applied to the eight weekly treatment comparisons.

Six of the eight weekly comparisons remain statistically significant after correction. Weeks 7 and 8 are not significant.

The linear treatment-by-week interaction coefficient is −0.003375, with p-value 5.37 × 10⁻¹⁴.

The categorical-week joint interaction test produces a p-value of 5.27 × 10⁻¹².

These results demonstrate that the treatment effect varies over time and is consistent with a novelty effect. They do not establish novelty as the only possible explanation.

### 8. Baseline-Adjusted Sensitivity Analysis

OLS regression with HC3 robust standard errors was used to adjust for:

- City.
- Signup age.
- Previous delivered orders.
- Previous delivered GMV.

| Metric | Unadjusted Difference | Adjusted Difference |
|---|---:|---:|
| Night orders per user | +0.09658 | +0.09678 |
| Night conversion | +0.353 pp | +0.355 pp |
| Variable CM per user | −₹12.73 | −₹12.73 |
| Fully loaded CM per user | −₹19.43 | −₹19.66 |

The adjusted estimates remain consistent with the unadjusted findings.

### 9. Methodology

- All 42,000 assigned customers were analysed using an assigned-user approach.
- Customers with zero night orders were retained.
- Conversion was measured as the proportion of assigned customers with at least one delivered night order.
- Night-order frequency was measured as delivered night orders per assigned user.
- AOV was calculated as night GMV divided by night orders.
- Welch tests and user-level bootstrap confidence intervals were used for continuous user-level outcomes.
- A user-cluster bootstrap and permutation test were used for AOV.
- Newcombe confidence intervals were used for conversion differences.
- Holm correction was applied to weekly significance tests.
- Weekly treatment effects were assessed using both linear and categorical-week interaction models.
- Baseline-adjusted estimates were calculated using OLS with HC3 robust standard errors.

### 10. Limitations

1. The experiment evaluates eight weeks of behaviour and does not establish long-term retention.
2. Signup-age balance differs statistically, although the standardized difference is small.
3. Weekly significance tests are subject to sampling uncertainty; Holm adjustment reduces multiple-testing risk.
4. The linear novelty model assumes a linear treatment-effect trend, which is why a categorical-week model was also evaluated.
5. Fully loaded margin uses an allocation of shared store-night costs and should be distinguished from incremental variable economics.
6. The analysis does not prove that free delivery is the only factor explaining the observed change in ordering behaviour.

### 11. Recommendation

The observed increase in night-order frequency does not justify an unrestricted free-delivery policy under the current economics.

Management should evaluate targeted delivery incentives, minimum-basket thresholds and more efficient night operations.

Any future experiment should evaluate both customer frequency and incremental contribution margin, with sufficient duration to distinguish short-term demand response from sustained behaviour.

**Final analytical conclusion:** Free delivery increases night-order frequency, but its variable contribution impact is negative and the frequency advantage fades substantially by the eighth week.
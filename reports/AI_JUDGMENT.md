# AI JUDGMENT & ANALYTICAL GOVERNANCE

**Project:** Zippto Night Owl

**Assessment:** GoTrust – Data Analyst (Gen AI) Build

**Date:** 25 December 2026

## 1. Purpose

AI was used as an analytical and development assistant throughout the Zippto Night Owl project. Its role was to accelerate data exploration, code development, statistical analysis and communication—not to replace data validation, statistical reasoning or business judgment.

The final conclusions were based on reproducible Python and DuckDB outputs, validated dataset checks and explicit financial assumptions.

## 2. Where AI added value

| Project activity | AI contribution | Evidence or verification |
|---|---|---|
| Data quality | Helped identify cleaning risks and design normalization, deduplication and refund-linking logic. | 12 full-dataset validation checks and 9 cleaning tests passed. |
| SQL analytics | Assisted in structuring analytical views and queries for the 12 business questions. | Query outputs were checked against expected dataset totals and independent calculations. |
| Unit economics | Helped translate the supplied cost definitions into contribution-margin calculations. | Revenue, rider, packaging and night-store costs were separately reconciled. |
| Experiment analysis | Assisted with statistical methodology, confidence intervals, balance checks and weekly treatment-effect analysis. | 6 experiment tests passed; statistical outputs were independently inspected. |
| Dashboard | Assisted with Streamlit implementation, visual design and debugging. | Python compilation, 15 automated tests, city-filter scenarios and experiment-filter independence were verified. |
| Executive communication | Assisted in translating analytical results into a CFO decision memo. | Financial recommendations were checked against the underlying SQL and experiment reports. |

## 3. Critical judgments made during analysis

### A. Do not treat all missing values as errors

The raw dataset contained 299,820 missing cells. AI-assisted analysis helped distinguish meaningful missingness from data-quality defects.

Blank promo codes were preserved because they can represent orders without a recorded promotion. Missing delivery durations on refunds and cancelled orders were not replaced with zero.

**Judgment:** Missing values must be interpreted according to business meaning, not removed or imputed indiscriminately.

### B. Do not assume every timestamp uses the same timezone

The dataset contained 102,224 explicit UTC timestamps and 238,025 timezone-naive timestamps. The supplied documentation identified the respective source conventions.

**Judgment:** UTC records were converted to IST, while app timestamps were interpreted as IST. This was essential to avoid misclassifying orders around midnight, the 04:00 boundary and the launch cutoff.

### C. Do not equate experiment lift with commercial success

Free delivery increased night-order frequency by 14.85%, but did not significantly improve conversion or AOV. Variable contribution margin decreased by ₹12.73 per assigned user.

**Judgment:** Increased order frequency is not sufficient justification for a subsidy when incremental contribution deteriorates.

### D. Distinguish variable and fully loaded profitability

Night orders generated positive variable contribution before shared store-night costs. Including the full night-store operating cost resulted in negative overall night contribution.

The experiment analysis allocated shared store-night costs across orders in active store-nights. That allocation is an accounting comparison, not a separate causal estimate of fixed-cost changes.

**Judgment:** Both margin measures must be explained separately to avoid misleading management.

### E. Do not claim that novelty is proven

The free-delivery frequency advantage declined over the eight-week analysis, approaching zero by week eight.

**Judgment:** The pattern is consistent with a novelty effect, but the evidence does not prove novelty is the only explanation.

## 4. Human oversight and verification

AI-generated suggestions and code were not treated as verified results.

The project retained the following controls:

- Raw source records were preserved locally and excluded from the public repository.
- Store references were used as the authoritative source for city normalization.
- Duplicate groups with conflicting business fields were rejected rather than silently resolved.
- Refund events were preserved and linked to their original delivered orders.
- All 42,000 experiment-assigned customers, including zero-order customers, were retained in the experiment denominator.
- Twelve full-dataset cleaning checks and fifteen automated unit tests passed.
- SQL outputs, financial reconciliations and experiment estimates were reviewed before being used in the dashboard and CFO memo.
- Dashboard filters were tested to ensure the experiment remained an all-city analysis.

Final metric interpretation, acceptance of assumptions and the business recommendation remained subject to human review.

## 5. Limitations and risks requiring attention

1. **Observation period:** The experiment covers eight weeks and cannot establish long-term customer retention or sustained behaviour.
2. **Statistical interpretation:** Statistical significance does not automatically establish commercial importance.
3. **Cost allocation:** Fully loaded experiment margins depend on allocating shared store-night costs.
4. **Experiment-window reconciliation:** Initial dataset inspection identified 30 non-test night-window records on 23 November 2026. Subsequent reconciliation confirmed that all 30 were `REFUNDED` events, with no delivered night orders on that date. Refunds are linked to their original delivered orders and attributed to the original order's date, city and night/day classification. The aggregate experiment view therefore contains 29,343 delivered night orders through 22 November, matching the eight-week panel covering 28 September–22 November 2026. No additional experiment week or recalculation is required.
5. **Causal interpretation:** Random assignment supports intention-to-treat comparisons, but results remain specific to the observed experiment, its duration and measured outcomes.

## 6. AI in the delivered application

The Streamlit dashboard uses deterministic DuckDB queries, Pandas transformations and Plotly visualizations.

An AI model is not used to calculate KPIs, manufacture statistical results or dynamically change business conclusions. The displayed figures come from the analytical database and generated experiment reports.

This separation keeps dashboard outputs reproducible and inspectable.

## 7. Final judgment

The strongest analytical conclusion is not that night delivery has no demand. It is that demand under the current operating structure does not translate into sustainable contribution margin.

The evidence supports discontinuing blanket free delivery, investigating night-store and delivery economics, and testing a smaller operational footprint before considering expansion.

**AI's contribution was to accelerate analysis and expose issues for investigation. The responsibility for validating evidence, interpreting uncertainty and making the final business recommendation remained with the analyst.**

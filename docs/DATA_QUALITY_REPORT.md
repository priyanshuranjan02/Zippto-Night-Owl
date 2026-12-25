# Zippto Night Owl — Data Quality & Cleaning Report

**Dataset:** Zippto Night Owl v1.1  
**Project:** GoTrust — Data Analyst (Gen AI), Build  
**Status:** The M1 data-quality and cleaning workflow is complete. This report documents source inspection, cleaning decisions, full-dataset validation, and the automated cleaning tests. Downstream business, experiment, and dashboard results are documented in the linked reports below.

## 1. Scope and source files

The analysis uses the supplied 16-week dataset. The raw source files are retained unchanged in the local `data/raw/` directory and are excluded from the public Git repository.

| File | Rows / records | Use |
|---|---:|---|
| `orders.csv` | 340,249 | Order events, delivery, discounts, refunds, timestamps and test flags |
| `customers.csv` | 42,000 | Customer dimension |
| `stores.csv` | 28 | Store-to-city mapping and night-enabled flag |
| `riders.csv` | 240 | Rider dimension |
| `experiment_assignment.csv` | 42,000 | Customer-level experiment assignment |
| `cost_rider_by_hour.csv` | 24 | Rider cost by hour |
| `cost_sheet.json` | — | Gross margin, packaging and night-store cost assumptions |
| `questions.md` | — | Business questions and definitions |

## 2. Cleaning decisions and affected rows

### 2.1 Duplicate order rows

- Raw order rows: **340,249**.
- Distinct `order_id` values before cleaning: **336,547**.
- Excess duplicate rows removed: **3,702**, across 3,702 repeated `order_id` groups.
- Duplicate groups were compared after canonical city mapping and timestamp normalization. The repeated records agree on the business fields; some copies differ in city spelling and/or source/timestamp representation.
- The pipeline rejects conflicting duplicate groups rather than silently choosing between different business values. For matching groups, one representative row is retained and the duplicate copies are preserved in the returned audit data during the run.

### 2.2 City spelling and aliases

- There are **13 raw city labels** representing **4 canonical cities**.
- **102,359 raw order rows** have a city label that differs from the canonical city for the referenced store.
- The pipeline uses `stores.csv` (`store_id` → canonical `city`) as the authoritative mapping rather than relying on fuzzy text replacement.
- Observed aliases include:
  - `Bangalore`, `BLR`, `bengaluru ` → `Bengaluru`
  - `mumbai`, `Bombay` → `Mumbai`
  - `gurugram`, `Gurgaon` → `Gurugram`
  - `hyderabad `, `Hyd` → `Hyderabad`
- The recorded correction count is measured on raw order rows, before duplicate removal.

### 2.3 Mixed UTC and IST timestamps

- **102,224 raw rows** have explicit UTC timestamps ending in `Z`; all belong to `legacy_pos`.
- **238,025 raw rows** have timezone-naive ISO timestamps; all belong to `app` and are interpreted as IST, consistent with the supplied dataset documentation.
- The pipeline converts `legacy_pos` timestamps from UTC to `Asia/Kolkata` and localizes `app` timestamps to `Asia/Kolkata`.
- All timestamps are normalized before duplicate comparison and before deriving local date, hour, night/day, or launch-window membership.
- Night is defined using the normalized IST timestamp: local hour 00:00 through 03:59. 04:00 is day.
- The launch cutoff is `2026-09-28 00:00:00 Asia/Kolkata`.
- The initial scan found no unrecognized or unparseable timestamp formats.

### 2.4 Refund rows

- Raw refund rows: **10,128**.
- Unique refund rows after deduplication: **10,005** (123 repeated rows removed as part of the overall duplicate cleanup).
- Refund events have `status=REFUNDED`, negative GMV and order IDs ending in `-R`.
- The pipeline preserves refunds as separate negative financial events, removes the `-R` suffix to identify the original order, and links each refund to a delivered order.
- **10,005 / 10,005** unique refunds linked successfully in the cleaning run.
- Refunds are not counted as additional delivered orders. For refund-rate and net-GMV calculations, they must be attributed to the original order's city and IST order-time classification.

### 2.5 Test orders and non-delivered statuses

- Raw rows marked as test: **917**.
- Unique test orders after deduplication: **900**.
- Of those unique test orders, **870** are delivered and **30** are cancelled.
- The 900 unique test orders are excluded from business analysis.
- Cancelled orders are kept separate from delivered-order business metrics.
- Customer dimension misses observed in the initial scan are confined to test orders.

## 3. Missing-value treatment

The initial order-file profile contained **299,820 missing cells**:

- `promo_code`: **280,899** missing values. A blank promo code is treated as “no promo code recorded”; it is not automatically imputed or used as a reason to drop the order.
- `delivered_minutes`: **18,921** missing values. These occur on refund and cancelled rows; they are not treated as zero delivery duration. Delivered rows have a delivery duration.

No blanket `dropna()` or blanket zero-imputation is applied. Missing values are interpreted according to field meaning and order status.

## 4. Reconciliation after cleaning

| Stage / category | Rows |
|---|---:|
| Raw order rows | 340,249 |
| Less: duplicate rows removed | (3,702) |
| Unique order rows after deduplication | 336,547 |
| Less: unique test orders excluded | (900) |
| Non-test business records | 335,647 |

The non-test business records reconcile by status:

| Status | Cleaned records |
|---|---:|
| `DELIVERED` | **316,981** |
| `REFUNDED` | **10,005** |
| `CANCELLED` | **8,661** |
| **Total** | **335,647** |

The required base for the 12 business questions is the **316,981 cleaned, non-test delivered orders**, with linked refund events joined separately where the metric requires refunds.

## 5. Full-dataset validation results

The current `validate_cleaning_result` run passed all **12** checks:

1. Raw-row reconciliation.
2. Unique order IDs after deduplication.
3. Duplicate count consistency.
4. Test/business partition reconciliation.
5. No test orders in business data.
6. Business status reconciliation.
7. Unique delivered-order IDs.
8. Negative GMV on refund rows.
9. Refund linkage to delivered originals.
10. IST timezone normalization.
11. Canonical city availability.
12. Delivered-status consistency.

## 6. Automated unit tests

The current pytest suite passed **9 tests**:

- Duplicate removal after timestamp normalization.
- UTC-to-IST conversion.
- Test-order exclusion.
- Refund preservation and linking.
- Rejection of conflicting duplicates.
- Rejection of unknown store IDs.
- Rejection of invalid UTC timestamp representation.
- City normalization using the authoritative store reference.
- Preservation of legitimate NULL values for promo codes and undelivered-order durations.

Command used:

```bash
python -m pytest -v
```

Result: **9 passed**.

These unit tests use small synthetic fixtures. The 12 full-dataset checks separately validate the supplied dataset's reconciliation and key invariants.

## 7. Reproducible cleaning pipeline and generated artifacts

The command below reruns the cleaning and full-dataset validation from the unchanged raw source files:

```bash
python -m src.run_data_quality
```

The successful run produced:

| Output | Rows / checks | Purpose |
|---|---:|---|
| `orders_cleaned.csv` | 335,647 | Non-test records across delivered, refunded and cancelled statuses |
| `orders_delivered.csv` | 316,981 | Cleaned delivered-order base |
| `refunds_linked.csv` | 10,005 | Refund events linked to delivered originals |
| `orders_cancelled.csv` | 8,661 | Non-test cancelled records |
| `test_orders_excluded.csv` | 900 | Unique test orders excluded from business analysis |
| `duplicate_rows_removed.csv` | 3,702 | Duplicate source rows removed |
| `validation_results.csv` | 12 checks | Machine-readable validation outcomes |
| `data_quality_audit.json` | 12 passed, 0 failed | Machine-readable audit summary |

The generated `data/processed/` outputs remain local and are excluded from Git because they contain row-level records.

## 8. Cost inputs retained for unit-economics analysis

The supplied cost definitions are:

- Gross margin on goods: **22%**.
- Packaging: **₹7 per order**.
- Night store cost: **₹2,300 per night-enabled store-night**.
- Rider cost: **₹58** at 00:00–03:59; **₹42** at 04:00–05:59 and 22:00–23:59; **₹34** at 06:00–21:59.
- Net revenue definition from the dataset inspection: `0.22 × (GMV − discount) + delivery_fee`.

For the later contribution-margin calculation, night-store cost must be allocated across the full grid of night-enabled store × in-scope night date, including store-nights with zero orders. This report does not calculate contribution margin or make a profitability recommendation.

## 9. Limitations and downstream analysis

- The pytest suite does not contain explicit automated tests for the exact 00:00/04:00 IST night-window boundary or the 28 September 2026 launch cutoff. The night-window and launch-cutoff rules are defined and applied in the downstream SQL analytical views; this report does not claim boundary-specific unit-test coverage.
- The reproducible runner `python -m src.run_data_quality` now writes the cleaned CSV outputs, `validation_results.csv`, and `data_quality_audit.json` under `data/processed/`. These generated row-level outputs are excluded from the public repository.
- This report covers the M1 data-quality workflow; it does not present downstream KPI calculations or make profitability recommendations. For completed downstream results, see the [business-question outputs](../reports/business_answers/answer_table.csv), [free-delivery experiment report](../reports/experiment_analysis/EXPERIMENT_ANALYSIS.md), [CFO Decision Memo](../reports/CFO_DECISION_MEMO.md), and [live dashboard](https://zippto-midnight-insights.streamlit.app/).

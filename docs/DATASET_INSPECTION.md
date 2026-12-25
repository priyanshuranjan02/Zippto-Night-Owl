# Zippto Night Owl v1.1 — Dataset Inspection

## Archive inventory

| File | Rows (excluding header) | Purpose |
|---|---:|---|
| `orders.csv` | 340,249 | Raw orders, delivery, discounts, refunds, timestamps and test flags |
| `customers.csv` | 42,000 | Customer dimension |
| `stores.csv` | 28 | Store/city and night-enabled flag |
| `riders.csv` | 240 | Rider/city dimension |
| `experiment_assignment.csv` | 42,000 | One experiment assignment per customer |
| `cost_rider_by_hour.csv` | 24 | Rider cost for each hour |
| `cost_sheet.json` | — | Gross margin, packaging and night-store cost assumptions |
| `questions.md` | — | Authoritative metric definitions and 12 questions |
| `README.md` | — | Dataset documentation |

## Raw order profile

- 340,249 raw rows and 336,547 distinct `order_id` values.
- 3,702 excess rows across 3,702 repeated `order_id` groups. Each repeated group has two rows.
- Repeated IDs have no conflicts in customer, store, rider, status, GMV, discount, delivery fee, promise/delivery minutes or test flag. Some copies differ in city spelling and/or source/timestamp representation. After timezone normalization, timestamps in every repeated-ID group agree.
- Raw statuses: 321,328 `DELIVERED`; 10,128 `REFUNDED`; 8,793 `CANCELLED`.
- After one-row-per-`order_id` deduplication: 317,851 delivered; 10,005 refunded; 8,691 cancelled.
- Raw test rows: 917. After deduplication: 900 unique test orders (870 delivered, 30 cancelled). All 917 raw rows missing a customer dimension match are flagged `is_test=True`; no non-test row has a missing customer match.
- After deduplication and test-order exclusion: 316,981 delivered, 10,005 refund rows and 8,661 cancelled rows. The required business-question base is the 316,981 cleaned, non-test delivered orders; refunds are joined separately for net/refund analysis.
- `delivered_minutes` is blank on 18,921 raw rows, exactly the raw refund plus cancelled rows; delivered rows have a delivery duration. Blank promo codes are optional and are not inherently a quality error.

## Data-quality issues detected

### Duplicates

Deduplicate by `order_id`, retaining one record per ID. This removes 3,702 raw rows. Before finalizing the cleaning implementation, preserve a duplicate audit table with the original rows and chosen survivor rule.

### City aliases

There are 13 raw city labels for four actual cities. 102,359 raw rows use a non-canonical spelling/alias. Use `stores.csv` (`store_id` → canonical city) as the authoritative mapping rather than relying only on fuzzy text replacement.

- Bengaluru aliases: `Bangalore`, `BLR`, `bengaluru ` → `Bengaluru`
- Mumbai aliases: `mumbai`, `Bombay` → `Mumbai`
- Gurugram aliases: `gurugram`, `Gurgaon` → `Gurugram`
- Hyderabad aliases: `hyderabad `, `Hyd` → `Hyderabad`

### Mixed timestamps

- 102,224 raw rows have explicit UTC `Z` timestamps; all belong to `legacy_pos`.
- 238,025 raw rows have timezone-naive ISO timestamps; all belong to `app` and should be interpreted as IST, consistent with the dataset README.
- Normalize both sources to timezone-aware IST before deriving local date/hour, night/day, launch inclusion or deduplicating. The repeated order IDs with different timestamp/source representations resolve to the same instant after conversion.
- No unrecognized or unparseable timestamp formats were found in the initial scan.

### Refund representation

- Refunds are separate rows with `status=REFUNDED`, negative GMV and IDs ending in `-R`.
- After deduplication there are 10,005 unique refund rows; every one matches a delivered order when the `-R` suffix is removed.
- Preserve refund rows as negative events; do not count them as additional delivered orders. Join them to the original order for city, local order time and night/day attribution.

### Test and non-delivered rows

- Exclude the 900 unique test orders from analysis.
- Exclude cancelled rows from delivered-order business metrics.
- Keep refund rows in a separate linked refund fact for net GMV and refund-rate calculations.

## Dimensions and cost inputs

- `customers.csv`: 42,000 unique customers; four canonical cities; no missing dimension fields.
- `stores.csv`: 28 unique stores, seven per city; 16 night-enabled stores and 12 not night-enabled.
- `riders.csv`: 240 unique riders, 60 per city.
- `experiment_assignment.csv`: 42,000 unique customers assigned once on 2026-09-28. Group counts: 21,098 `free_delivery`, 20,902 `control`.
- All store and rider references in raw orders match their dimensions. Customer misses are confined to test orders.
- `cost_sheet.json`: gross margin on goods = 22%; packaging = ₹7/order; night-store cost = ₹2,300 per night-enabled store-night. Net revenue definition: `22% × (GMV − discount) + delivery_fee`.
- `cost_rider_by_hour.csv`: 24 hourly rates; ₹58 at 00:00–03:59, ₹42 at 04:00–05:59 and 22:00–23:59, ₹34 at 06:00–21:59.

## Required business definitions

- Night = local IST hour 00:00 through 03:59; 04:00 is day.
- Since launch = local IST timestamp on/after 2026-09-28 00:00.
- The data spans local IST 2026-08-03 06:00:31 through 2026-11-23 05:03:47.
- The since-launch slice has 57 calendar dates represented, including 30 non-test night-window rows on 2026-11-23. Use the explicit timestamp cutoff and the brief's definitions rather than hard-coding an assumed 56-day slice.
- For store costs, create the full grid of night-enabled store × each in-scope night date, including zero-order store-nights. Do not divide a zero-order store-night by zero or silently drop that fixed cost. Confirm the date-grid endpoint against the final report window during metric implementation.

## Key metric logic to implement

- Q1: count distinct, non-test `DELIVERED` order IDs after timestamp/city cleaning.
- Q2/Q9: link negative refund rows (`-R`) to their delivered source order; attribute refunds to original order city and IST night/day. Net GMV = delivered GMV − refunded GMV magnitude.
- Q6/Q7: order contribution before fixed store cost = `0.22 × (GMV − discount) + delivery_fee − rider_cost_by_order_hour − ₹7 packaging`. Subtract allocated night-store cost at store-night level, retaining empty store-nights in the total. For a city or overall per-order margin, divide total contribution after all applicable store-night costs by the relevant delivered order count.
- Q12: use all assigned users in denominators (including zero-night-order users); compare treatment/control on an intention-to-treat basis. Check baseline balance, and report effect sizes with confidence intervals and significance rather than relying on raw order totals.

This document describes the initial structural/data-quality inspection stage, before downstream analysis was completed. It is not the final metric computation or CFO conclusion; completed business KPIs and experiment results are documented in the downstream project reports and dashboard.

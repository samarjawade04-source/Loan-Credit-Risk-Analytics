# Phase 2, Task 6 — Final Financial Reconciliation & Independent KPI Benchmark Report

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 6 — Final Financial Reconciliation & Independent KPI Benchmark Generation  
**Bound Production Run ID:** `20261222T133151Z_97aedc5e` (`schema v1.0.0`, `kpi_definitions v1.0.0`)  
**Bound Cleaned Parquet SHA-256:** `893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79`  
**Cleaned Rows / Columns:** `2,260,668` / `72` (`33` quarantined rows excluded)  
**Overall Recommendation:** **`PASS`** (ready for Phase 2, Task 7 final sign-off / Phase 3 handoff pending approval)

---

## 1. Execution Summary

- **Generator:** `src/calculate_kpi_benchmarks.py` (bounded batch reads `batch_size=100_000`, exact `Decimal` `ROUND_HALF_UP`, SHA-256 verified before calculation)
- **Duration:** `24.85s`
- **Peak RSS (approx.):** `397.73 MB`
- **Production files modified:** **None** (raw gzip, cleaned/quarantine Parquet, and `cleaning_run_manifest.json` untouched)
- **Cross-platform benchmark fixtures generated (zero borrower-level IDs):**
  - `docs/kpi_benchmarks.json`
  - `docs/kpi_benchmarks.csv`
  - `docs/portfolio_reconciliation.csv`
  - `docs/cohort_reconciliation.csv`

---

## 2. Final KPI Benchmark Catalog (`19` Total: `16` Feasible + `3` Unsupported)

### Computed Benchmarks (`13`)

| KPI ID | Metric Name | Scope | Actual Value | Unit | Cross-Platform Tolerance |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `KPI-01` | Total Distinct Loans | All valid loans | `2,260,668` | count | Exact (`0`) |
| `KPI-02` | Requested Loan Amount | All valid loans | `$34,016,115,925.00` | USD | Exact (`$0.00`) |
| `KPI-03` | Originated / Funded Principal | All valid loans | `$34,004,208,600.00` | USD | Exact (`$0.00`) |
| `KPI-04` | Outstanding Principal | All valid loans | `$9,510,384,856.44` | USD | Exact (`$0.00`) |
| `KPI-05a` | Snapshot Charge-Off Share | All valid loans (descriptive) | `11.8796%` (`268,559 / 2,260,668`) | pct | `±0.0001` pct pts |
| `KPI-05b` | Resolved-Cohort Charge-Off Rate | **Dev cohorts only** (holdout frozen) | `36m_dev = 13.1316%` (`42,095 / 320,563`); `60m_dev = 25.9120%` (`4,539 / 17,517`) | pct | `±0.0001` pct pts |
| `KPI-06` | Default Status Rate (Snapshot) | All valid loans | `0.001769%` (`40 / 2,260,668`) | pct | `±0.000001` pct pts |
| `KPI-07` | Gross Principal Loss Proxy (Signed) | Standard `Charged Off` (`268,559`) | `$2,999,584,427.15` | USD | Exact (`$0.00`) |
| `KPI-08` | Estimated Net Principal Loss Proxy (Signed) | Standard `Charged Off` (`268,559`) | `$2,728,895,582.55` | USD | Exact (`$0.00`) |
| `KPI-09` | Net Principal Loss Rate Proxy | **Dev cohorts only** (holdout frozen) | `36m_dev = 6.4782%`; `60m_dev = 16.8532%` | pct | `±0.0001` pct pts |
| `KPI-10` | Recovery Rate (Gross & Net) | Standard `Charged Off` (`268,559`) | `gross = 10.8285%`; `net = 9.0242%` | pct | `±0.0001` pct pts |
| `KPI-11` | Weighted Avg Contractual Interest Rate | All valid loans | `13.3824%` | pct | `±0.0001` pct pts |
| `KPI-12` | Loss Concentration / Pareto Share | Descriptive CO by grade (`A`–`G`) | `A=3.8585%`, `B=15.2092%`, `C=29.4875%`, `D=24.0966%`, `E=16.9620%`, `F=7.7259%`, `G=2.6603%` (sum = **`100.0000%`**) | pct | `±0.0001` pct pts |

### Deferred Policy-Simulation KPIs (`3` — Feasible, No Policy Rules Evaluated Yet)
- `KPI-13` (Retained Loan Count & Funded Volume): `DEFERRED_TO_POLICY_SIMULATION`
- `KPI-14` (Historical Losses Excluded): `DEFERRED_TO_POLICY_SIMULATION`
- `KPI-15` (Good Loans Excluded): `DEFERRED_TO_POLICY_SIMULATION`

### Unsupported KPIs (`3` — No Fabricated Values)
- `KPI-16` (Fixed-Horizon Default Rate 12m/24m PD): missing `default_date`, `chargeoff_date`, monthly panel history.
- `KPI-17` (Realized Investor IRR / ROI): missing dated monthly cash-flow history and servicing/tax adjustments.
- `KPI-18` (Total Applicant Approval Rate): rejected applications excluded from scope.

---

## 3. Portfolio Population Reconciliation (`n = 2,260,668`)

| Group | Count | Share (%) | Funded Principal ($) | Outstanding Principal ($) | Role |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Standard `Fully Paid` | `1,076,751` | `47.6298%` | `$15,210,022,825.00` | `$0.00` | Resolved good |
| Standard `Charged Off` | `268,559` | `11.8796%` | `$4,177,988,425.00` | `$0.00` | Resolved charged off |
| **Standard Resolved Subtotal** | **`1,345,310`** | **`59.5094%`** | **`$19,388,011,250.00`** | **`$0.00`** | Primary resolved denominator |
| `Current` | `878,317` | `38.8521%` | `$14,002,818,250.00` | `$9,125,761,309.86` | Unresolved active (NOT success) |
| `In Grace Period` | `8,436` | `0.3732%` | `$149,085,700.00` | `$92,044,361.52` | Unresolved delinquent |
| `Late (16-30 days)` | `4,349` | `0.1924%` | `$75,633,975.00` | `$47,949,885.63` | Unresolved delinquent |
| `Late (31-120 days)` | `21,467` | `0.9496%` | `$363,792,975.00` | `$244,246,366.34` | Unresolved delinquent |
| `Default` | `40` | `0.0018%` | `$574,025.00` | `$382,933.09` | Separate from `Charged Off` |
| **Unresolved Subtotal** | **`912,609`** | **`40.3690%`** | **`$14,591,904,925.00`** | **`$9,510,384,856.44`** | `100%` of outstanding balance |
| Legacy policy (`FP` / `CO`) | `2,749` (`1,988` / `761`) | `0.1216%` | `$24,292,425.00` | `$0.00` | Descriptive only |
| **All Valid Issued Loans** | **`2,260,668`** | **`100.0000%`** | **`$34,004,208,600.00`** | **`$9,510,384,856.44`** | Reconciled |

---

## 4. Recovery Sensitivity Analysis (`n = 268,559` Standard `'Charged Off'`)

| Scenario | Aggregate Loss Proxy ($) | Delta vs. Baseline ($) | Role / Caveat |
| :--- | ---: | ---: | :--- |
| **Baseline — Net Recovery Credit (signed)** | **`$2,728,895,582.55`** | `$0.00` | Primary approved proxy (`85` rows `< -$0.01`, `86` rows `< $0.00` preserved signed) |
| **Alternative — Gross Loss (0% recovery credit)** | `$2,999,584,427.15` | `+$270,688,844.60` | Upper-bound principal loss proxy assuming zero net recovery |
| **Interpretive Check — Capped at Zero** | `$2,728,964,874.19` | `+$69,291.64` | Floors negative rows for interpretive check only; does NOT replace signed baseline |

*(Source-precision vs cleaned-precision difference of `+$11.66` on `collection_recovery_fee` is documented in `docs/financial_precision_policy.md`.)*

---

## 5. Cohort Eligibility Reconciliation (No Holdout Rates Exposed)

| Cohort | Total Chronological | Standard Resolved (`FP` / `CO`) | Unresolved | Default | Legacy Excl. | Final Eligible | Sept Buffer (Total / Resolved) | Eligible Funded ($) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `36m_dev` (`2011–2014`) | `320,563` | `320,563` (`278,468` / `42,095`) | `0` | `0` | `0` | `320,563` | `320,563` / `320,563` | `$3,958,332,900.00` |
| `36m_holdout` (`2015`) | `283,173` | `283,026` (`240,894` / `42,132`) | `147` | `0` | `0` | `283,026` | `194,363` / `194,357` | `$3,624,300,800.00` |
| `60m_dev` (`2011–2012`) | `17,517` | `17,517` (`12,978` / `4,539`) | `0` | `0` | `0` | `17,517` | `17,517` / `17,517` | `$335,103,975.00` |
| `60m_holdout` (`2013`) | `34,392` | `34,382` (`25,736` / `8,646`) | `10` | `0` | `0` | `34,382` | `22,503` / `22,503` | `$710,517,425.00` |
| `excluded` (all other) | `1,605,023` | `689,822` (`518,675` / `171,147`) | `912,452` | `40` | `2,749` | `689,822` | `0` / `0` | `$10,759,756,150.00` |
| **Total** | **`2,260,668`** | **`1,345,310`** | **`912,609`** | **`40`** | **`2,749`** | **`1,345,310`** | — | **`$19,388,011,250.00`** |

*(Holdout charge-off rates, loss rates, policy thresholds, and policy savings were **not** calculated or exposed.)*

---

## 6. Automated Test Results

| Command | Result | Duration |
| :--- | :--- | ---: |
| `.\.venv\Scripts\python.exe -m pytest tests\test_kpi_validation.py -v --tb=short` | **`6 passed, 0 failed, 0 skipped, 0 errors`** | `0.27s` |
| `.\.venv\Scripts\python.exe -m pytest tests\test_cleaning_unit.py tests\test_cleaning_integration.py tests\test_cleaning_validation.py tests\test_kpi_validation.py -v --tb=short` | **`47 passed, 0 failed, 0 skipped, 0 errors`** (`29` unit + `6` integration + `6` validation + `6` KPI) | `24.23s` |

*(No code coverage percentage is claimed because no coverage instrumentation tool was run.)*

---

## 7. Remaining Limitations & Recommendation

- Proxy loss metrics are estimated accounting proxies (not audited GAAP losses); recovery composition remains unverified.
- Contractual `int_rate` (`13.3824%` weighted avg) is origination pricing only, not realized investor return.
- Snapshot charge-off share (`11.8796%`) mixes mature and immature vintages and must not be confused with resolved-cohort rates (`KPI-05b`) or fixed-horizon PD (`KPI-16`).
- **Recommendation:** **`PASS`** — ready for user review and approval before any subsequent task or Phase 3 PostgreSQL work.

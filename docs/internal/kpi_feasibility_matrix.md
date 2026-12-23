# KPI Feasibility Matrix — Loan & Credit Risk Analytics

**Phase:** Phase 1, Task 7 — Reconciled 1:1 with `docs/kpi_definitions.md`  
**Total Unique Metrics:** **`19`** (`7` Supported | `9` Supported with limitations | `3` Unsupported)

| KPI ID | Metric Name | Formula Summary | Feasibility Status | Supporting Evidence | Primary Limitation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `KPI-01` | Total Distinct Loans | `COUNT(DISTINCT id)` | **Supported** | `2,260,668` unique IDs, `0` dupes | Issued loans only |
| `KPI-02` | Requested Loan Amount | `SUM(loan_amnt)` | **Supported** | `$34,016,115,925`, `0` nulls | Differs from `funded_amnt` on `2,065` older rows |
| `KPI-03` | Originated / Funded Principal | `SUM(funded_amnt)` | **Supported** | `$34,004,208,600`, `0` nulls | Legacy policy-code context |
| `KPI-04` | Outstanding Principal | `SUM(out_prncp)` | **Supported** | `$9,510,384,856`, `0` nulls | Snapshot balance (inferred ~Mar/Apr 2019) |
| `KPI-05a` | Snapshot Charge-Off Share | `Charged Off / All Loans` | **Supported** | `268,559 / 2,260,668 = 11.88%` | Mixes mature & immature/unresolved loans |
| `KPI-06` | Default Status Rate | `Default / All Loans` | **Supported** | `40 / 2,260,668 (<0.01%)` | Transitional snapshot status only |
| `KPI-11` | Weighted Avg Interest Rate | `SUM(int_rate * funded_amnt) / SUM(funded_amnt)` | **Supported** | `int_rate` float (`5.31–30.99`), `0` nulls | Contractual rate ≠ realized revenue |
| `KPI-05b` | Resolved-Cohort Charge-Off Rate | `CO / (FP + CO)` (mature cohort) | **Supported with limitations** | Clean cutoffs (`36m: 2011–2015`, `60m: 2011–2013`) | Lifetime snapshot rate, not fixed-horizon PD |
| `KPI-07` | Gross Principal Loss Proxy | `SUM(funded_amnt - total_rec_prncp)` (`CO`, signed) | **Supported with limitations** | `$2,999,584,427.15`; `out_prncp = $0` on all CO | Derived proxy; no explicit column |
| `KPI-08` | Estimated Net Principal Loss Proxy | `Gross Proxy - (recoveries - fee)` (`CO`, signed) | **Supported with limitations** | `$2,728,895,570.89`; `fee <= recoveries` | `86` rows `< -$0.01`; recovery composition unverified |
| `KPI-09` | Net Principal Loss Rate Proxy | `Net Loss Proxy / Resolved funded_amnt` | **Supported with limitations** | Mature resolved cohorts by `term` | Inherits proxy + recovery-lag caveats |
| `KPI-10` | Recovery Rate (Gross & Net) | `rec` or `(rec - fee) / Gross Proxy` | **Supported with limitations** | `$324.81M` gross / `$54.12M` fee | Composition unverified; recovery lag |
| `KPI-12` | Loss Concentration / Pareto | `Segment Loss Proxy / Total Loss Proxy` | **Supported with limitations** | Complete `grade`, `purpose`, `addr_state` | Inherits `KPI-08` proxy caveat |
| `KPI-13` | Retained Count & Funded Volume | `COUNT/SUM WHERE passes_rule` | **Supported with limitations** | Origination-time whitelist on mature cohorts | Issued loans only |
| `KPI-14` | Historical Losses Excluded | `SUM(net_loss_proxy WHERE NOT passes_rule)` | **Supported with limitations** | Retrospective dev/holdout evaluation | Not guaranteed future savings |
| `KPI-15` | Good Loans Excluded | `COUNT/SUM FP WHERE NOT passes_rule` | **Supported with limitations** | Exact `Fully Paid` counts in mature cohorts | Issued-loan opportunity cost only |
| `KPI-16` | Fixed-Horizon PD (12m / 24m) | Event-dated default within `H` months | **Unsupported** | No `default_date`, `chargeoff_date`, or monthly tape | Do not claim without panel data |
| `KPI-17` | Realized Investor IRR / ROI | Time-weighted cash-flow XIRR | **Unsupported** | No monthly dated cash-flow history | Cannot compute true return |
| `KPI-18` | Total Applicant Approval Rate | `Issued / (Issued + Rejected)` | **Unsupported** | Rejected file excluded | Out of scope for issued-only data |

---

## Reconciled Counts Check

- **Supported:** `KPI-01`, `KPI-02`, `KPI-03`, `KPI-04`, `KPI-05a`, `KPI-06`, `KPI-11` = **`7`**
- **Supported with limitations:** `KPI-05b`, `KPI-07`, `KPI-08`, `KPI-09`, `KPI-10`, `KPI-12`, `KPI-13`, `KPI-14`, `KPI-15` = **`9`**
- **Unsupported:** `KPI-16`, `KPI-17`, `KPI-18` = **`3`**
- **Total:** `7 + 9 + 3 = 19` (exact 1:1 match with [kpi_definitions.md](../kpi_definitions.md)).

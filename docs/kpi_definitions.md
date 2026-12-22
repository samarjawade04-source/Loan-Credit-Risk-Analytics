# KPI Definitions — Loan & Credit Risk Analytics

**Phase:** Phase 1, Task 7 — Finalized Metric Catalog (19 Unique Metrics: `7` Supported, `9` Supported with limitations, `3` Unsupported)

> **Outcome & Accounting Safeguards:**
> - Preserve all **9 exact original `loan_status` strings**.
> - **Never** classify `Current`, `In Grace Period`, `Late (16-30 days)`, or `Late (31-120 days)` as `Fully Paid` or successful repayments.
> - Keep `Default` (`40` rows) strictly separate from realized `Charged Off` (`268,559` rows).
> - Retain legacy `Does not meet the credit policy.*` loans (`2,749` rows) in descriptive portfolio reporting; **exclude** them from primary cohort/policy evaluations.
> - **Preserve signed proxy values** for financial reconciliation — never silently floor negative values to zero.
> - Do **not** describe proxy losses as audited principal losses, `int_rate` as realized revenue/profitability, or historical policy exclusions as guaranteed future savings.

---

## 1. Proposed Outcome Mapping (Exact `loan_status` Values, `n = 2,260,668`)

| Exact `loan_status` Value | Count | Outcome Category | Primary Resolved Analysis? | Policy Simulation / Holdout? |
| :--- | ---: | :--- | :--- | :--- |
| `Fully Paid` | `1,076,751` | `resolved_good` | **Yes** | **Yes** (mature cohorts only) |
| `Charged Off` | `268,559` | `resolved_charged_off` | **Yes** | **Yes** (mature cohorts only) |
| `Default` | `40` | `unresolved_default_status` | **No** (separate) | **No** (sensitivity only) |
| `Current` | `878,317` | `unresolved_active` | **No** | **No** |
| `In Grace Period` | `8,436` | `unresolved_delinquent` | **No** | **No** |
| `Late (16-30 days)` | `4,349` | `unresolved_delinquent` | **No** | **No** |
| `Late (31-120 days)` | `21,467` | `unresolved_delinquent` | **No** | **No** |
| `Does not meet the credit policy. Status:Fully Paid` | `1,988` | `legacy_policy_fully_paid` | **No** (descriptive only) | **No** |
| `Does not meet the credit policy. Status:Charged Off` | `761` | `legacy_policy_charged_off` | **No** (descriptive only) | **No** |
| **Total Reconciled** | **`2,260,668`** | — | `1,345,310` resolved | `36m: 603,589` / `60m: 51,899` resolved |

---

## 2. Unique KPI Catalog (`KPI-01` to `KPI-18`, 19 Metrics Total)

### Supported Metrics (`7`)

1. **`KPI-01` — Total Distinct Loans**
   - **Formula:** `COUNT(DISTINCT id)` | **Fields:** `id` | **Pop:** Valid numeric-ID loans (`2,260,668`; excludes 33 footer rows) | **Units:** Count | **Null/Zero:** `0` nulls, `0` duplicates.
2. **`KPI-02` — Requested Loan Amount**
   - **Formula:** `SUM(loan_amnt)` | **Fields:** `loan_amnt` | **Pop:** Valid loans in scope (`$34,016,115,925` total) | **Units:** USD (`$`) | **Note:** Differs from `funded_amnt` on `2,065` older rows (`$11,907,325` diff).
3. **`KPI-03` — Originated / Funded Principal**
   - **Formula:** `SUM(funded_amnt)` | **Fields:** `funded_amnt` | **Pop:** Valid loans in scope (`$34,004,208,600` total) | **Units:** USD (`$`) | **Note:** Verified Identity B exact `$0.00` on all active `Current` and `Default` loans.
4. **`KPI-04` — Outstanding Principal**
   - **Formula:** `SUM(out_prncp)` | **Fields:** `out_prncp` | **Pop:** Valid loans in scope (`$9,510,384,856` total) | **Units:** USD (`$`) | **Note:** Snapshot balance only (inferred ~Mar/Apr 2019).
5. **`KPI-05a` — Snapshot Charge-Off Share (Portfolio-Wide)**
   - **Formula:** `COUNT(loan_status = 'Charged Off') / COUNT(DISTINCT id)` (plus dollar-weighted variant using `funded_amnt`) | **Pop:** All valid loans in scope (`268,559 / 2,260,668 = 11.88%`) | **Units:** `%` | **Zero denom:** `NULL`.
   - **Distinction:** Descriptive snapshot share across *all* loans (including `Current`/unresolved). Do **not** confuse with `KPI-05b`!
6. **`KPI-06` — Default Status Rate (Snapshot)**
   - **Formula:** `COUNT(loan_status = 'Default') / COUNT(DISTINCT id)` | **Pop:** Valid loans in scope (`40 / 2,260,668 < 0.01%`) | **Units:** `%` | **Zero denom:** `NULL`. Kept separate from `Charged Off`.
7. **`KPI-11` — Funded-Amount-Weighted Average Interest Rate**
   - **Formula:** `SUM(int_rate * funded_amnt) / SUM(funded_amnt)` | **Fields:** `int_rate`, `funded_amnt` | **Units:** `%` | **Zero denom:** `NULL` | **Note:** Contractual origination pricing only — **not** realized revenue or yield.

### Supported with Limitations (`9`)

8. **`KPI-05b` — Resolved-Cohort Charge-Off Rate**
   - **Formula:** `COUNT(Charged Off) / COUNT(Fully Paid OR Charged Off)` (plus dollar-weighted variant on `funded_amnt`) | **Pop:** Term-mature cohorts, excluding legacy policy and unresolved loans | **Units:** `%` | **Zero denom:** `NULL` | **Limitation:** Lifetime snapshot rate (not fixed-horizon PD); always stratify by `term`.
9. **`KPI-07` — Gross Principal Loss Proxy (Signed)**
   - **Formula:** `funded_amnt - total_rec_prncp` (aggregated via `SUM(...)` over `loan_status = 'Charged Off'`) | **Fields:** `funded_amnt`, `total_rec_prncp`, `loan_status` | **Portfolio Sum:** `$2,999,584,427.15` (`268,559` loans) | **Units:** USD (`$`) | **Safeguard:** Preserve signed values (no silent flooring); `22` `Charged Off` loans equal `$0.00`. Estimated accounting proxy — no explicit `charged_off_principal` column exists.
10. **`KPI-08` — Estimated Net Principal Loss Proxy (Signed)**
    - **Formula:** `(funded_amnt - total_rec_prncp) - (recoveries - collection_recovery_fee)` | **Portfolio Sum:** `$2,728,895,570.89` (`gross $2,999,584,427.15 - net recovery $270,688,856.26`) | **Double-count safeguard:** `collection_recovery_fee` subtracted from `recoveries` **once** (`0` rows where `fee > recoveries`) | **Units:** USD (`$`) | **Critical safeguard:** Preserve signed values. **`86` `Charged Off` loans have negative net loss proxy (`< -$0.01`)**, demonstrating the simple principal-recovery assumption is unreliable (composition of `recoveries` cannot be conclusively separated into principal vs. interest/fees/settlements).
    - **Required sensitivity analysis (Phase 2):** Report alongside (a) **Gross Principal Loss Proxy** (0% recovery credit), (b) **Net Recovery Credit** (baseline: `recoveries - fee`), and (c) **Capped-at-Zero** view (for interpretive check only, keeping raw signed totals visible).
11. **`KPI-09` — Net Principal Loss Rate Proxy**
    - **Formula:** `SUM(net_loss_proxy WHERE Charged Off) / SUM(funded_amnt WHERE Fully Paid OR Charged Off)` | **Pop:** Term-mature resolved cohorts, separated by `term` | **Units:** `%` | **Zero denom:** `NULL` | **Limitation:** Inherits `KPI-08` proxy and recovery-lag caveats.
12. **`KPI-10` — Recovery Rate (Gross & Net)**
    - **Formula:** Gross = `SUM(recoveries) / SUM(gross_loss_proxy)`; Net = `SUM(recoveries - collection_recovery_fee) / SUM(gross_loss_proxy)` (`Charged Off` loans) | **Units:** `%` | **Zero denom:** `NULL` | **Limitation:** Recovery composition unverified; newer charge-offs have shorter collection windows.
13. **`KPI-12` — Loss Concentration / Pareto Share**
    - **Formula:** `Segment SUM(net_loss_proxy) / Total Eligible SUM(net_loss_proxy)` | **Units:** `%` | **Zero denom:** `NULL` | **Limitation:** Inherits `KPI-08` proxy caveat; display alongside funded-volume share.
14. **`KPI-13` — Policy Simulation: Retained Loan Count & Funded Volume**
    - **Formula:** `COUNT(DISTINCT id)` and `SUM(funded_amnt)` where `passes_rule = TRUE` | **Pop:** Mature issued loans (dev or frozen holdout), excluding legacy policy loans | **Units:** Count / USD (`$`) | **Limitation:** Issued loans only (excludes rejected applicants).
15. **`KPI-14` — Policy Simulation: Historical Losses Excluded**
    - **Formula:** `SUM(net_loss_proxy)` where `passes_rule = FALSE` and `loan_status = 'Charged Off'` | **Units:** USD (`$`) | **Limitation:** Retrospective counterfactual only — **not guaranteed future savings**.
16. **`KPI-15` — Policy Simulation: Good Loans Excluded**
    - **Formula:** `COUNT(DISTINCT id)` and `SUM(funded_amnt)` where `passes_rule = FALSE` and `loan_status = 'Fully Paid'` | **Units:** Count / USD (`$`) | **Limitation:** Issued-loan opportunity cost only.

### Unsupported Metrics (`3`)

17. **`KPI-16` — Fixed-Horizon Default Rate (12m / 24m PD):** Missing `default_date`, `chargeoff_date`, and monthly status history.
18. **`KPI-17` — Realized Investor IRR / ROI:** Missing dated cash-flow history and servicing/tax adjustments.
19. **`KPI-18` — Total Applicant Approval Rate:** Rejected applications excluded (`rejected_2007_to_2018Q4.csv.gz` not used).

# Cohort Definition & Frozen Split Design

**Phase:** Phase 1, Task 7 — Approved Cohort Design with Limitations  
**Dataset:** `data/raw/accepted_2007_to_2018Q4.csv.gz` (`2,260,668` valid unique loans)

---

## 1. Observation Period (Inferred, Not Official)

- **Verified CSV dates:** `issue_d` `2007-06` to `2018-12` (`139` months); `last_pymnt_d` max `2019-03` (`853,003` loans); `next_pymnt_d` peak `2019-04` (`912,221` loans, max `2019-05` with `105` loans); `last_credit_pull_d` peak `2019-03` (`1,371,381` loans, max `2019-04` with `2` loans).
- **Verified Kaggle API metadata:** `lastUpdated: 2019-04-10T18:03:34.347Z`.
- **Status:** No explicit `as_of_date` column exists. The **late-March / early-April 2019** observation period is **inferred, not verified**.
- **Critical Policy-Simulation Disclosure:** Outcome availability at each historical policy decision date *cannot* be reconstructed from a single static snapshot. Accordingly, Phase 2–4 policy evaluations are **retrospective historical policy simulations with chronological holdout**, **NOT** verified point-in-time historical backtests.

---

## 2. Frozen Term-Separated Cohort Tracks

| Track | Period Role | Origination Window (`issue_d`) | Total Rows Before Exclusions | Legacy Policy Excluded | Unresolved Excluded | Resolved Eligible (`FP` + `CO`) | Unresolved % |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: |
| **36 months (Primary)** | **Development (Train)** | **`2011-01` – `2014-12`** | `320,563` | `0` | `0` | **`320,563`** (`278,468` FP / `42,095` CO) | `0.00%` |
| **36 months (Primary)** | **Holdout (Test — FROZEN)** | **`2015-01` – `2015-12`** | `283,173` | `0` | `147` | **`283,026`** (`240,894` FP / `42,132` CO) | `0.05%` |
| **36 months (Subtotal)** | Primary Mature Cohort | `2011–2015` | `603,736` | `0` | `147` | **`603,589`** | `0.024%` |
| **60 months (Secondary)** | **Development (Train)** | **`2011-01` – `2012-12`** | `17,517` | `0` | `0` | **`17,517`** (`12,978` FP / `4,539` CO) | `0.00%` |
| **60 months (Secondary)** | **Holdout (Test — FROZEN)** | **`2013-01` – `2013-12`** | `34,392` | `0` | `10` | **`34,382`** (`25,736` FP / `8,646` CO) | `0.03%` |
| **60 months (Subtotal)** | Secondary Mature Cohort | `2011–2013` | `51,909` | `0` | `10` | **`51,899`** | `0.019%` |

*(Portfolio exclusions from primary policy tracks: `2007–2010` era including all `2,749` legacy credit-policy loans; immature `2016–2018` 36m loans; immature `2014–2018` 60m loans. All excluded cohorts remain in full descriptive portfolio reporting.)*

---

## 3. Maturity-Buffer Sensitivity (September Cutoffs)

To test sensitivity near the inferred March 2019 snapshot boundary, also report the stricter **September cutoff** (~3 months additional resolution buffer):

| Track | Holdout Window | Total Rows | Unresolved Excluded | Resolved Eligible | Unresolved % |
| :--- | :--- | ---: | ---: | ---: | ---: |
| **36 months (Sensitivity)** | `2015-01` – `2015-09` (`2015Q1–Q3`) | `194,363` | `6` (`1` in Q1, `0` in Q2, `5` in Q3) | `194,357` | `0.003%` |
| **60 months (Sensitivity)** | `2013-01` – `2013-09` (`2013Q1–Q3`) | `22,503` | `0` (`0` in Q1–Q3) | `22,503` | `0.000%` |

*(For reference, censoring jumps sharply immediately after the frozen boundaries: 36m `2016Q1` = `6.59%` unresolved, `2016Q2` = `32.52%`; 60m `2014Q1` = `2.98%`, `2014Q2` = `16.56%`.)*

---

## 4. Holdout Freeze Rule

- Holdout boundaries (`36m: 2015`, `60m: 2013`) are **frozen** as of Phase 1 sign-off.
- Do **not** tune policy thresholds, select features, or pick final rules using holdout outcomes.
- No fixed-horizon default rates (e.g., 12m / 24m PD) may be claimed from these cohorts.

# Dataset Candidates & Feasibility Audit

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 1, Task 3 — Dataset Source Research and Selection  
**Status:** Research completed — **no dataset downloaded yet**  
**Hardware Constraint:** 12 GB RAM, ~269 GB free storage (requires chunked/Parquet/PostgreSQL workflows rather than loading full raw CSVs with naive defaults).

> **Verification Note:** All details below distinguish between **source-documented / search-reported** metadata and **independently verified** facts. Because no files have been downloaded and Kaggle/Figshare pages were not interactively logged into, exact file contents, headers, row counts, and extraction dates remain **unverified** until downloaded and audited locally.

---

## 1. Source Comparison Table

| Criterion | Candidate 1: Figshare `LC DATA` | Candidate 2: Kaggle `All Lending Club loan data` | Candidate 3: Kaggle `Lending Club 2007-2020Q3` |
| :--- | :--- | :--- | :--- |
| **Exact Name** | LC DATA | All Lending Club loan data | Lending Club 2007-2020Q3 |
| **Publisher / Author** | Yuhao Zhu (published 2024-04-30, v1) | Nathan George (`wordsforthewise`, v3, updated 2019-04-10) | `bojrick.eth` (`ethon0426`) |
| **Source URL / DOI** | `https://doi.org/10.6084/m9.figshare.25721328.v1` | `https://www.kaggle.com/datasets/wordsforthewise/lending-club` | `https://www.kaggle.com/datasets/ethon0426/lending-club-20072020q1` |
| **Original Provenance** | Archived Lending Club public historical loan data | Lending Club public site (`lendingclub.com/info/download-data.action`), preprocessed to strip `%` from `int_rate`/`revol_util` (`github.com/nateGeorge/preprocess_lending_club_data`) | Mirror of Lending Club public historical downloads |
| **License** | **`null` / Unspecified in official Figshare API** (corrected from earlier search-summary error) | **`CC0: Public Domain`** (verified via Kaggle API & HTML JSON-LD: `creativecommons.org/publicdomain/zero/1.0/`); note LendingClub original TOS caveat below | `CC0: Public Domain` (reported; not yet API-verified) |
| **Access / Account** | Public DOI API (MD5 verified) — **held due to unspecified license** | Free Kaggle account or Kaggle API token required | Free Kaggle account / API token required |
| **Included Files** | `Loan_status_2007-2020Q3.csv` + `LCDataDictionary.xlsx` | `accepted_2007_to_2018Q4.csv.gz` / `.csv` + `rejected_2007_to_2018Q4.csv.gz` / `.csv` (API-verified) | Consolidated 2007–2020 CSV/archive (**exact file list unverified**) |
| **Reported Size** | `1,773,470,505` B (~1.65 GiB) CSV + `23,094` B (~22.55 KiB) dictionary (API-verified) | Compressed: `648,053,013` B total (`accepted`: `392,582,231` B; `rejected`: `255,470,782` B). Uncompressed: `accepted` `1,675,133,810` B (~1.56 GiB); `rejected` `1,782,281,620` B (~1.66 GiB) (API-verified) | ~356–505 MB compressed across mirrors; >1 GB uncompressed (unverified) |
| **Reported Row / Col Count** | Exact file counts **unverified** (not downloaded) | Accepted CSV reported ~2,260,701 × 151 (community-reported; **unverified locally**) | ~2,925,492–2,925,493 × ~141–142 (literature-reported; **unverified**) |
| **Origination Coverage** | 2007–2020Q3 (implied by filename; **unverified**) | 2007–2018Q4 (excludes 2019–2020Q3; URL column added as of 2018 Q2 per publisher) | 2007–2020Q1 or 2020Q3 (**slug vs. title mismatch; unverified**) |
| **Snapshot / Observation Date** | **Unverified** | **Unverified** (dataset last updated `2019-04-10T18:03:34.347Z`; exact max `last_pymnt_d` unverified) | **Unverified** |
| **Bundled Data Dictionary** | **Yes** (`LCDataDictionary.xlsx` included) | **No** (Kaggle blocked duplicate `.xlsx`; use verified GitHub mirror below) | **Unverified** |

### Supporting Data Dictionary References

- **Bundled:** `LCDataDictionary.xlsx` inside Figshare DOI `10.6084/m9.figshare.25721328`.
- **External Mirrors (reference only):**
  - `https://github.com/CorySimon/lendingClub/blob/master/data/LCDataDictionary.xlsx`
  - `https://github.com/d-osei/Lending-Club-Loan-Data/blob/master/LCDataDictionary.csv`
- **Alternative small teaching subset (NOT recommended as primary due to size):** OpenIntro `loans_full_schema` (10,000 rows × 55 variables).

---

## 2. Documented Field Availability (Standard Lending Club Issued-Loan Schema)

> Based on the documented `LCDataDictionary` schema. Actual presence, naming, formatting, and null rates in the chosen file **must be independently verified after download**.

| Required Concept | Lending Club Field Name (Documented) | Status | Notes |
| :--- | :--- | :--- | :--- |
| Unique loan identifier | `id` | Documented | Verify uniqueness, nulls, and trailing footer/summary rows after download. |
| Loan amount | `loan_amnt` (and `funded_amnt`) | Documented | Verify whether `loan_amnt == funded_amnt` across rows. |
| Issue date | `issue_d` | Documented | Format typically `Mon-YYYY` (month-level precision, not exact day). |
| Loan term | `term` | Documented | String values (e.g., `36 months`, `60 months`). |
| Loan status | `loan_status` | Documented | Snapshot status (`Fully Paid`, `Charged Off`, `Current`, `Late`, `Default`, etc.). |
| Interest rate | `int_rate` | Documented | Often formatted as percentage string in some CSV exports. |
| Credit grade & subgrade | `grade`, `sub_grade` | Documented | Lending Club internal risk grades (`A`–`G`, `A1`–`G5`). |
| Annual income | `annual_inc` | Documented | Self-reported / verified status flagged separately (`verification_status`). |
| Debt-to-income ratio | `dti` | Documented | Verify outliers/missing values (especially joint loans). |
| Employment length | `emp_length` | Documented | Categorical string (`< 1 year`, `10+ years`, etc.); verify missingness. |
| Loan purpose | `purpose` | Documented | Categorical borrower-stated purpose. |
| Geographic region | `addr_state` | Documented | US 2-letter state code. |
| Received principal | `total_rec_prncp` | Documented | Post-origination cumulative principal paid to date. |
| Outstanding principal | `out_prncp` | Documented | Remaining principal balance at snapshot date. |
| Recoveries | `recoveries` | Documented | Post charge-off gross recovery amount. |
| Collection recovery fees | `collection_recovery_fee` | Documented | Post charge-off collection fees. |
| Charged-off principal | *Not an explicit column* | **Derivable (verify)** | Must check whether `funded_amnt - total_rec_prncp` reconciles cleanly for `Charged Off` loans. |
| Default / charge-off date | *Not available* | **Unavailable** | Standard Lending Club exports do **not** include `default_date` or `chargeoff_date`. Only `last_pymnt_d` (last payment month) and `last_credit_pull_d` exist as rough proxies. |

---

## 3. Preliminary Analytical Feasibility

| Analytical Capability | Feasibility | Notes & Constraints |
| :--- | :--- | :--- |
| **Portfolio KPI analysis** | **High** | Total issued amount, loan count, weighted avg interest rate, status mix, balance metrics all supported. |
| **Borrower risk segmentation** | **High** | Grade/subgrade, income, DTI, `emp_length`, `purpose`, `addr_state` well represented in schema. |
| **Default & charge-off analysis** | **High (snapshot)** | Supported via `loan_status`, keeping right-censoring in mind for immature/active loans. |
| **Net principal loss analysis** | **Medium–High (derived)** | Supported via derived principal loss minus net recoveries (`recoveries - collection_recovery_fee`); exact accounting must be audited post-download. |
| **Recovery analysis** | **High** | Direct fields: `recoveries` and `collection_recovery_fee`. |
| **Comparable vintage analysis** | **Medium** | Can group by `issue_d` (month/quarter/year) and `term`, **but** must filter/adjust for seasoning (immature 2019–2020 vintages are heavily right-censored). |
| **Historical lending policy simulation** | **Medium (issued-only caveat)** | Can simulate approval/cutoff rules on *issued* loans only (e.g., filtering by grade/DTI/income). Cannot measure rejected-applicant false negatives without complete application data. |
| **Chronological holdout backtesting** | **Medium–High** | Possible using `issue_d` train/test splits on matured vintages, **strictly dropping post-origination leakage columns** (`total_rec_prncp`, `out_prncp`, `recoveries`, `last_pymnt_d`, etc.). |
| **Fixed-horizon default (e.g., 12m/24m PD)** | **Not strictly supported** | No dated monthly payment/status history and no exact `default_date`/`chargeoff_date`. Do not claim exact horizon-based default rates without panel data. |

---

## 4. Dataset Limitations

1. **Issued-loan data only (not complete applications):** Approved/funded loans suffer from selection/approval bias. Candidate 2 provides a separate `rejected_2007_to_2018Q4.csv` file, though with a much smaller set of features.
2. **Static snapshot, not longitudinal panel:** Only one status per loan as of the dataset extraction date—no monthly repayment tape or transition dates.
3. **No explicit charge-off/default date:** `last_pymnt_d` is only a proxy for when payments stopped, not the official charge-off date.
4. **Right-censoring on newer vintages:** Loans issued in 2016–2020 (especially 60-month loans) may still be `Current` at the snapshot date, biasing naive lifetime default rates downward.
5. **Memory footprint on 12 GB RAM:** Loading a ~1.65–1.68 GB CSV naively into pandas can spike RAM usage beyond 4–6 GB. Use `chunksize`, selective `usecols`, explicit dtypes, Parquet (`pyarrow`), and PostgreSQL 19 for scalable processing.
6. **External macro / regulatory context:** Underlying data originates from a discontinued public retail investor program of a single US P2P lender (2007–2020) and reflects historical US credit conditions.

---

## 5. Recommendations (Updated After Official API Verification)

### Recommended Primary Dataset (Conditional GO)
**Candidate 2: Kaggle — `All Lending Club loan data` (`wordsforthewise/lending-club`, v3)**  
- **URL:** `https://www.kaggle.com/datasets/wordsforthewise/lending-club`
- **Verified Metadata:** Official Kaggle API (`v1/datasets/view` & `v1/datasets/list`) and JSON-LD confirm `licenseName: "CC0: Public Domain"` (`https://creativecommons.org/publicdomain/zero/1.0/`), `currentVersionNumber: 3`, `lastUpdated: 2019-04-10T18:03:34.347Z`, publisher `Nathan George`.
- **Why selected:**
  - Verified explicit license tag (`CC0: Public Domain`), unlike Figshare `LC DATA` whose official API returned `license: null`.
  - Well-documented preprocessing (`github.com/nateGeorge/preprocess_lending_club_data`) and direct provenance from LendingClub's historical download portal.
  - Includes both `accepted_2007_to_2018Q4.csv` (`.gz`) and `rejected_2007_to_2018Q4.csv` (`.gz`).
- **Redistribution & TOS Caveat:** The uploader notes that LendingClub later added a Terms-of-Service popup to its original download page. Therefore:
  - **Analytical use & publishing derived/aggregated portfolio insights:** Permitted / standard practice.
  - **Redistributing raw data or borrower-level records:** Do **not** commit or redistribute raw/processed borrower-level CSVs (already excluded by `.gitignore`).

### Held / Deferred Candidate
**Candidate 1: Figshare — `LC DATA` (`10.6084/m9.figshare.25721328.v1`)**  
- **Status:** **Not downloaded — held due to unspecified license.**
- Official Figshare API (`/v2/articles/25721328` and `/versions/1`) returns `"license": {"value": null, "name": null, "url": null}`, correcting the earlier search-summary claim of `CC BY 4.0`.

---

## 6. Remaining Verification Requirements (Post-Approval, Before Full Analysis)

1. User downloads `accepted_2007_to_2018Q4.csv.gz` (and optionally `rejected_2007_to_2018Q4.csv.gz`) from Kaggle into `data/raw/`, plus a verified data dictionary (`LCDataDictionary.xlsx` or `.csv` from GitHub, both confirmed HTTP `200` via `HEAD`).
2. Verify actual file sizes, SHA-256 hashes, CSV row count, column count, column names, trailing footer rows, and delimiter/encoding.
3. Verify compatibility of the downloaded `LCDataDictionary` against all columns present in `accepted_2007_to_2018Q4.csv`.
4. Verify exact `issue_d` min/max range and inspect `last_pymnt_d` and `last_credit_pull_d` (without treating their max values as a verified observation date).
5. Confirm accounting reconciliation for `Charged Off` loans (`funded_amnt`, `total_rec_prncp`, `out_prncp`, `recoveries`, `collection_recovery_fee`).
6. Inspect `loan_status` categories, duplicates on `id`, and missingness in key borrower fields.

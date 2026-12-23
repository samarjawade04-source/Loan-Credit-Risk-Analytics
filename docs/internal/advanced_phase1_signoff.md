# Advanced Edition Phase 1 sign-off

**PASS.** The local repository improvements are complete. The original analysis, production data and approved Tasks 1–3 dashboard changes were preserved.

## Implementation

- The README now labels 36-month baseline and retained-loan rates separately. It retains the Windows, Linux and macOS setup paths and distinguishes the browser preview, synthetic demo and full local reproduction.
- `requirements.txt` lists 14 direct runtime dependencies. `requirements-dev.txt` adds pytest. `constraints.txt` pins 58 packages across the three target platforms, with markers where needed. Unused Jupyter server packages and the unconditional Windows-only `pywinpty` pin were dropped.
- Moved 25 audit, sign-off, development and related evidence files into `docs/internal/`. Updated references in the portfolio docs, source notebooks and benchmark script. The memo, portfolio materials, methodology and aggregate result directories remain accessible. No evidence was deleted.
- Added a GitHub Actions workflow for CPython 3.13 on Windows, Linux and macOS. It installs the test environment and runs synthetic cleaning, statistical and policy tests without a private dataset or database.
- Added an MIT license for original project code and separate third-party notices. The standalone demo generates 24 fictional loans and two invented footer rows from seed 202603. Tests compare the generated CSV to the checked-in sample and verify missing values, DTI anomalies, quarantine counts and the signed loss proxy through the existing cleaner.

## Verification

| Check | Result |
| --- | --- |
| Fresh Windows public setup | Pinned smoke dependencies installed, `pip check` passed, 29 tests passed. |
| Isolated Windows CI commands | Test dependencies installed and passed `pip check`. 35 cleaning and demo tests and 5 statistical and policy tests passed. The raw-source sample test was deliberately deselected. Parsed and checked workflow settings locally. |
| Consolidated local regression | **76 passed in 72.78 seconds, no skips**, using the fresh pinned environment and the existing PostgreSQL warehouse. |
| Notebook execution evidence | The regression validates the locally archived execution counts against the public notebook code. All five public notebook sources have empty outputs and execution counts. |
| Numerical claims | Recomputed 36-month baseline shares as 42,095 / 320,563 = **13.13%** in development and 42,132 / 283,026 = **14.89%** in holdout. The corresponding retained shares are 37,892 / 299,379 = **12.66%** and 35,250 / 251,519 = **14.01%**. The retained rate increased **1.36 percentage points** using unrounded rates. Q01, Q07, Q14 and the 60-month September sensitivity matched canonical outputs. |
| Dashboard consistency | Compared 68 report definition JSON files with the saved PBIX. One visual differs only in its `$schema` URL. All report property content matches. Decoded all four 2,388 × 1,492 screenshots. The PBIX hash matches the approved Task 2 export, so Desktop refresh and its native DAX tests were not repeated. |
| Preservation and publication scope | All 170 captured fingerprints for prior dashboard work, raw and processed data, and analytical outputs matched. Reviewed candidate paths, CSV headers, notebook outputs and credential patterns. Raw and processed data, the populated PBIX and model, detailed Power BI evidence and credentials remain excluded. The demo CSV is the only candidate with loan-level identifiers and they are generated. |

The GitHub workflow has no remote execution result yet. Native Linux and macOS installation and runtime checks remain pending. Existing snapshot, selection, financial-proxy and redistribution limitations still apply. [Project limitations](../limitations.md) · [Third-party notices](../../THIRD_PARTY_NOTICES.md)

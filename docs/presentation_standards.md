# Presentation, Currency & Metric Formatting Standards

**Project:** Loan & Credit Risk Analytics  
**Status:** **APPROVED** (Phase 2, Task 7 — applies to all future notebooks, SQL reports, Power BI dashboards, Excel workbooks, and portfolio materials)

---

## 1. Currency Formatting (USD Only)

- **Currency:** The Lending Club dataset is denominated strictly in **United States Dollars (USD)**.
- **Symbol:** Always display the dollar sign (**`$`**) consistently for USD.
- **Prohibitions:**
  - Never display INR or the rupee symbol (`₹`) for unconverted USD amounts.
  - Do **not** perform currency conversion unless explicitly approved.
  - Never add `$` to loan counts, ratios, or percentages.
- **Locale:** English (United States) numeric formatting (`,` thousands separator, `.` decimal separator).
- **Detailed Financial Amounts (2 decimal places):**
  - Example: **`$34,004,208,600.00`**, **`$2,728,895,582.55`**
- **Compact Financial Amounts (dashboards / KPI cards / chart axes):**
  - Example: **`$34.00B`**, **`$270.69M`**, **`$150.00K`**
- **Negative / Signed Amounts:**
  - Format with a leading minus sign before `$`: **`-$200.00`**, **`-$0.01`**.
  - **Preserve signed negative financial values** — never silently floor negative proxy losses to `$0.00`.
- **Context Labeling:** Explicitly note `USD` in chart titles, table headers, or dashboard headers where financial amounts appear.

---

## 2. Numbers, Counts & Percentages

- **Loan Counts:** Whole numbers with US thousands separators — e.g., **`2,260,668`**, **`268,559`**, **`33`**.
- **Standard Percentages:** Two decimal places by default in executive visuals — e.g., **`11.88%`**; four decimal places in cross-platform benchmark tables — e.g., **`11.8796%`**.
- **Small Nonzero Percentages:** Retain sufficient decimal places so small nonzero values never render misleadingly as `0.00%` (e.g., Snapshot Default Status Rate: **`0.0018%`** or **`0.001769%`**, never `0.00%`).
- **Precision Rule:** Preserve full exact `Decimal` precision internally; apply display rounding **only** at the presentation layer.
- **Percentages vs. Percentage Points:** Distinguish `%` (relative rate or share) from `pct pts` / `pp` (absolute difference between two percentages, e.g., `±0.0001 pct pts`).

---

## 3. Visual Design & Accessibility Standards

- **Aesthetic:** Restrained, institutional financial-analytics palette on clean light backgrounds.
- **Standard Semantic Palette:**

| Category | Hex Code | Usage |
| :--- | :---: | :--- |
| **Resolved / Fully Paid** | `#1F6F8B` | Slate teal — completed healthy loans |
| **Charged Off / Loss Proxy** | `#B83B3B` | Muted crimson — realized charge-offs & proxy losses |
| **Unresolved / Active / Delinquent** | `#D9822B` | Warm amber — `Current`, `In Grace Period`, `Late`, `Default` |
| **Legacy Policy / Excluded** | `#6C757D` | Neutral slate gray — excluded legacy policy loans |
| **Primary Accent / Structural** | `#2C3E50` | Deep charcoal navy — totals, benchmarks, headers |

- **Accessibility:** Never rely exclusively on color to convey meaning — always pair color with direct text labels, legends, markers, or table columns.
- **Chart Hygiene:**
  - Prefer horizontal/vertical bar charts, dot plots, and line charts over pie/donut charts.
  - Zero-based axes for bar charts; explicit units in axis titles.
  - No excessive gradients, drop shadows, decorative icons, or 3D effects.
  - Zero truncated labels, overlapping text, or broken currency symbols.
- **Cross-Platform Consistency:** Use identical KPI IDs (`KPI-01`–`KPI-18`) and metric names across Python, PostgreSQL SQL, Excel, and Power BI.

---

## 4. Mandatory Metric Terminology Safeguards

1. **Snapshot Charge-Off Share (`KPI-05a`)** is **not** a fixed-horizon probability of default (PD).
2. **Default Status Rate (`KPI-06`)** is distinct from **Charge-Off Share (`KPI-05a` / `KPI-05b`)** (`40` transitional `Default` loans vs. `268,559` `Charged Off` loans).
3. **Estimated Net Principal Loss Proxy (`KPI-08`)** is **not** an audited financial/GAAP loss.
4. **Contractual Interest Rate (`KPI-11`)** is origination pricing only — **not** realized investment yield or profitability.
5. **Outstanding Principal (`KPI-04`)** is a snapshot balance — **not** automatically equivalent to expected loss.
6. **Historical policy simulation (`KPI-13`–`KPI-15`)** is retrospective counterfactual evidence — **not** causal evidence or a guarantee of future savings.

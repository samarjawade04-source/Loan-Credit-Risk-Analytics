# AI Analytics Assistant Architecture

The Phase 4 assistant separates deterministic computation from language generation so financial figures are always grounded to verified aggregate artifacts or AST-validated read-only queries.

```mermaid
flowchart LR
    U["User Question (Streamlit / FastAPI)"] --> G["Prompt-Injection & Length Guard"]
    G --> R["Intent Router & Schema Context"]
    R --> SQL["sqlglot PostgreSQL AST Validator"]
    SQL --> E["Read-Only Executor (aggregate_local or postgres_readonly)"]
    E --> D["Small-Group Disclosure Guard (< 250 loans)"]
    D --> P["AI Provider (Offline / Mock / Optional External LLM)"]
    P --> V["Numerical Grounding Validator"]
    V --> O["Grounded Answer + SQL + Table + Chart + Sources"]
```

## Scope Disclosure: Intent-Based SQL Templates

The current Phase 4 pipeline uses **intent-based, AST-validated SQL templates** over 9 approved aggregate views (`analytics.vw_ai_*`) rather than unrestricted free-form LLM-generated SQL. This ensures deterministic SQL safety, strict grounding, and reproducible outputs across offline and optional external-LLM modes.

## Components

- `src/ai_assistant/providers.py` — `AIProvider` interface, `OfflineDeterministicProvider` (default, zero API cost), `MockLLMProvider` (testing), and `OpenAICompatibleProvider` (optional env-based credentials).
- `src/ai_assistant/sql_security.py` — `sqlglot` PostgreSQL AST validator enforcing single `SELECT`, approved aggregate views, column/function allowlists, complexity caps, `LIMIT <= 100`, and read-only execution.
- `src/ai_assistant/security.py` — Prompt-injection defense, numerical claim grounding check, and small-group suppression (`min_count=250`).
- `src/ai_assistant/service.py` — Shared QA pipeline, downloadable Markdown portfolio summary generator, and plain-language prediction explainer reused by both Streamlit and FastAPI.
- `sql/05_create_ai_readonly_role.sql` — Least-privilege PostgreSQL role template for optional live warehouse NL-to-SQL mode.

# AI SQL Security & Threat Model

Security is enforced through **application code, AST parsing, and least-privilege database controls** — never by prompt instructions alone.

| Threat | Control |
| --- | --- |
| Destructive SQL (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `CREATE`, `TRUNCATE`, `COPY`, `CALL`) | `sqlglot` PostgreSQL AST root check (`exp.Select` only) plus recursive walk blocking prohibited node types anywhere in the tree. |
| Multiple-statement injection (`; DROP ...`) | Rejects any SQL string parsing to `!= 1` statements. |
| Data-modifying CTEs (`WITH d AS (DELETE ...)`) & `SELECT INTO` | Blocked by recursive AST node check (`exp.Delete`, `exp.Insert`, `exp.Update`, `exp.Into`). |
| Unauthorized tables, schemas, or system catalogs (`fact_loans`, `staging.*`, `pg_catalog`) | Strict `analytics.vw_ai_*` allowlist + forbidden identifier list. |
| Unsafe functions (`pg_sleep`, `pg_read_file`, `dblink`, `current_setting`) | Explicit function allowlist and disallowed function list. |
| Borrower-level data leakage (`loan_id`, `member_id`, etc.) | Forbidden column list + aggregate-only views + small-group disclosure guard (`< 250` loans suppressed). |
| Resource exhaustion / DoS | Max 120 AST nodes, max 3 JOINs, max subquery depth 2, mandatory `LIMIT <= 100`, 5,000 ms PostgreSQL `statement_timeout`, 600-char question limit, 64 KB HTTP body limit, 60 req/min rate limit on `/analytics/*`. |
| Credential reuse | Live DB mode requires dedicated `AI_PGUSER` / `AI_PGPASSWORD` env vars (`sql/05_create_ai_readonly_role.sql`). Admin credentials are never reused. |
| Prompt injection & hallucinated metrics | `inspect_user_question` blocks injection/credential/borrower requests; `validate_numerical_grounding` rejects ungrounded LLM numbers and falls back to the verified deterministic summary. |

# AI Provider Setup Guide

The AI Analytics Assistant defaults to **zero-cost offline deterministic mode** and requires no API key for local or public deployments.

| Variable | Default | Purpose |
| --- | --- | --- |
| `AI_PROVIDER` | `offline` | `offline` (deterministic, no API), `openai_compatible` (optional external LLM). |
| `AI_SQL_BACKEND` | `aggregate_local` | `aggregate_local` (public, approved CSVs in memory) or `postgres_readonly` (optional local DB role). |
| `AI_API_KEY` | *(unset)* | Optional bearer key for an OpenAI-compatible LLM. Never commit or log. |
| `AI_API_BASE_URL` | `https://api.openai.com/v1` | Optional endpoint URL for OpenAI-compatible APIs. |
| `AI_MODEL` | `gpt-4o-mini` | Model name sent to the external provider. |
| `AI_TIMEOUT_SECONDS` | `12` | Request timeout (clamped 1–30 s). |

If `AI_API_KEY` is missing or the external provider fails, times out, returns malformed JSON, or produces ungrounded numbers, the service gracefully falls back to the **Offline Deterministic** provider and explicitly labels the response as a fallback.

**Privacy boundary:** Only pre-aggregated facts are ever transmitted to an external LLM — never borrower-level records, credentials, or historical model artifacts.

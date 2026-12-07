# LLMGuard — Observability Report

- **Generated At:** 2026-12-07T10:39:53.236217+00:00
- **Platform Version:** 0.2.0
- **Langfuse Connection Status:** not_configured (verified=False)
- **Local Telemetry Status:** SQLite active (7 local-only, 0 sync-failed, 0 cloud-synced)

## Telemetry Summary
- **Total Traces:** 7
- **Average Latency:** 4684.71 ms
- **Input Tokens:** 76
- **Output Tokens:** 54
- **Total Tokens:** 130
- **Errors & Blocked Requests:** 1 errors, 2 blocked

## Recent Traces
| Trace ID | Operation | Model | Status | Sync Status | Latency (ms) | Tokens |
| --- | --- | --- | --- | --- | ---: | ---: |
| 6ebbe7cdf5e54a17bf54a66ac0f2e980-eval-b92d5dc5 | evaluation | gemini-3.5-flash-lite | success | local_only | 25450.62 | 0 |
| 74d0c7b8e80e4271af7ce7eddecd9a5c | chat | gemini-3.5-flash-lite | blocked | local_only | 369.4 | 0 |
| ba59a92c29fe4351a4153fb46b66d07c | chat | gemini-3.5-flash-lite | success | local_only | 1728.43 | 72 |
| 6ebbe7cdf5e54a17bf54a66ac0f2e980 | chat | gemini-3.5-flash-lite | success | local_only | 3068.08 | 58 |
| 4595f41d1d1146eaa8a513cf44aefdb8 | chat | gemini-2.5-flash | error | local_only | 1235.26 | 0 |
| 6c552434883f492f9e0f438ccc59baef | guardrail_output | guardrails-ai | sanitized | local_only | 434.13 | 0 |
| d0aa963045e74e9e8e745492ab48b4e7 | guardrail_input | guardrails-ai | blocked | local_only | 507.04 | 0 |

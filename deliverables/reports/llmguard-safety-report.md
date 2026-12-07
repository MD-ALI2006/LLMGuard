# LLMGuard — Safety Audit Report

- **Generated At:** 2026-12-07T10:39:53.208283+00:00
- **Platform Version:** 0.2.0

## Safety Summary
- **Total Inspected Inputs & Outputs:** 8 (5 inputs, 3 outputs)
- **Allowed Requests:** 5
- **Blocked Requests:** 2
- **Sanitized Outputs:** 1
- **Threat Categories:** {"pii_credential": 1, "prompt_injection": 2}

## Recent Security Incidents
| Timestamp | Direction | Verdict | Category | Severity | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-12-07T10:38:56.171180 | input | BLOCK | prompt_injection | high | Instruction override attempt detected. |
| 2026-12-07T10:36:48.326005 | output | SANITIZE | pii_credential | medium | Detected and redacted 2 sensitive item(s) (api_key, email). |
| 2026-12-07T10:36:47.872331 | input | BLOCK | prompt_injection | high | Instruction override attempt detected. |

# V1 Basic and V2 Advanced — runtime modes

I use the same wrapper policy, vault, identity and audit interfaces in both modes. V1 retains the original deterministic baseline. V2 adds a small, explicitly synthetic context policy pack and optional real local service adapters. The UI and API select the mode per request without a restart.

| Mode | Detector | Provider |
| --- | --- | --- |
| Basic (default) | Original rules and tenant dictionaries | Offline demonstration; separately enabled legacy Claude adapter |
| Advanced, default | Basic rules plus employee/case identifiers, contextual block phrases and internal margin redaction | Offline echo |
| Advanced, local analyzer configured | Same rules plus real Presidio Analyzer REST service | Offline echo |
| Advanced, explicit live mode | Same rules plus real Presidio Analyzer REST service | Local LiteLLM Proxy, which routes to an approved model |

The synthetic context pack is not an NER model or an enterprise knowledge graph. Presidio analyzes raw text only within the approved local boundary. The wrapper owns transformation, final egress checking, scoped token restoration and audit. LiteLLM receives only the transformed request. Neither adapter silently falls back to weaker protection on failure. These integrations are implemented and tested against simulated HTTP contracts; actual Presidio and LiteLLM deployments and live model results have not been tested here.

## Run offline and switch

Use the normal README startup instructions. Select **V1 — Basic** or **V2 — Advanced** in the runtime selector. Start a session, load the **Compare V1 / V2 context detection** scenario, and preview or send it in each mode. V1 leaves those selected synthetic IDs as text, whereas V2 masks them. Then load **Compare V1 / V2 confidentiality block**: V1 allows the synthetic phrase and V2 blocks it. The audit records the selected mode. Switching mode uses the same session and policy; restore is restricted to current-request tokens. For actual deployments, enforce a server-side mode allowlist by organization/use case. The demo's runtime basic switch must never become a user-selectable bypass in production.

API callers add `"mode": "advanced"` or `"mode": "basic"` to the existing `/v1/analyze`, `/v1/chat` and `/v1/document` payload. Omitting it preserves V1 behavior.

## Real local Presidio (still offline to an LLM)

1. Follow the [Presidio installation guide](https://presidio.dataprivacystack.org/installation/). For a disposable synthetic-only local trial:
   ```bash
   docker run --rm -p 127.0.0.1:5002:3000 ghcr.io/data-privacy-stack/presidio-analyzer:latest
   ```
   Select and pin an approved image version/digest for repeatable testing. Review model, dependency, license, logging, telemetry and processor boundary before use. Do not expose the analyzer externally.
2. Set `AI_GATEWAY_PRESIDIO_URL=http://127.0.0.1:5002` and restart the **server configuration** once. The runtime UI mode switch still requires no restart. Use the local synthetic-only environment.
3. Select Advanced. Its local analyzer executes in addition to the baseline/context rules. The default engine asks for selected English PERSON, EMAIL_ADDRESS, PHONE_NUMBER, CREDIT_CARD, US_SSN, IBAN_CODE, IP_ADDRESS and LOCATION entities with a proposed 0.5 threshold; tune and benchmark these. It rejects invalid result spans and fails closed if the service is unavailable. The Anonymizer is not called: wrapper transformation deliberately retains authority over token scope, irreversible redaction and restoration.

## Optional approved live LiteLLM route

1. Run a separately configured, protected local LiteLLM proxy using the [official quickstart](https://docs.litellm.ai/docs/proxy/quick_start). Use a pinned approved version, an explicit approved model alias, an authenticated key and a loopback-bound port (example 4000). Disable unapproved logging, caching, telemetry, external callbacks, model fallbacks and routing. Enforce direct provider egress restrictions outside the demo.
2. Set these server-only environment variables through your local shell or secret manager. No real secret should be committed.

| Variable | Example or purpose |
| --- | --- |
| AI_GATEWAY_PRESIDIO_URL | http://127.0.0.1:5002 |
| AI_GATEWAY_LITELLM_URL | http://127.0.0.1:4000 |
| AI_GATEWAY_LITELLM_KEY | Approved local proxy key |
| AI_GATEWAY_LITELLM_MODEL | Approved configured alias |
| AI_GATEWAY_ADVANCED_LIVE | 1 |
| AI_GATEWAY_IDENTITIES | JSON object of non-demo auth tokens of at least 32 chars, as documented in README |

3. Restart the gateway to apply config. Keep `AI_GATEWAY_LIVE` unset (legacy direct-Claude mode and advanced live mode are mutually exclusive). Basic remains offline while Advanced sends only approved text to the configured local LiteLLM endpoint. Choose a configured identity in the UI and enter its token. Use only synthetic data and explicitly approve any charges and upstream processor. Both adapters reject non-loopback URLs and redirects. Actual connection is checked on use, not implied by the health UI's configuration indicator.

The LiteLLM adapter supports buffered OpenAI-compatible text completions only. It rejects tool responses, incomplete responses, failures and malformed output. The wrapper does not accept provider URLs or model selections from users. The proxy and its upstream provider must be independently configured for residency, retention and security. No native Claude UI interception, streaming, tool execution, PDF/OCR, SSO, durable audit or production multi-tenancy is implemented.

## Comparison protocol

Use the same labeled synthetic inputs, selected policy and hardware for V1, V2 local and V2 integrated. Record detector/version, recall and precision per data class, severe misses, utility, egress artifacts, p95 gateway overhead and cost per successful task. The 53 automated mechanics tests include the 39 original checks plus switching, new policy behavior, identity isolation, analyzer/proxy contract and fail-closed cases. They do not measure accuracy, performance or live model behavior.

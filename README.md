# AI Trust Gateway

**A configurable data-protection gateway for AI applications.**

Designed by **Abhilash Agarwal**. Local-first, AI-assisted prototype, version 0.2.0.

I have worked on enterprise software and, more recently, enterprise RAG and agentic AI through JedAI and Chipstack. In this project, I am applying that experience to a practical question: **how do we give an AI assistant useful context while controlling what crosses the provider boundary?**

My approach separates customer policy, detection, transformation, provider access and local response restoration. The same core can support different customers through configuration and adapters. This repository demonstrates that design with fictional data. It does not contain customer material, employer source code or production security claims.

## Industry reference

[Industry landscape, standards alignment, build/buy/hybrid decision and benchmark protocol](docs/INDUSTRY_REFERENCE.md). This is a documentation-based design review, not a vendor benchmark or a compliance claim.

## Runtime modes (V1 / V2)

- **V1 Basic:** original patterns and dictionaries, original offline demonstration.
- **V2 Advanced:** baseline rules plus a synthetic domain/context policy pack, optional local Presidio Analyzer, optional authenticated local LiteLLM gateway.
- The selector changes mode per request while the server is running. Offline is the default for both. No vendor services are needed for the synthetic comparison.
- Select the comparison scenarios to see employee/case identifiers masked and an unreleased-roadmap phrase blocked in V2. The audit includes the selected mode.
- [Setup, modes, actual integration configuration and comparison protocol](docs/ADVANCED_MODE.md). Actual local services and live inference were not exercised; simulated HTTP transports verify adapter contracts.

## Run locally

Requires Python 3.12. From the repository root:

```bash
python -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install and start:

```bash
python -m pip install -r requirements.txt
python -m uvicorn gateway.app:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open **http://127.0.0.1:8000**. The default provider is offline and makes no network request. Keep this demo on loopback and use synthetic data only. The API documentation schema is available at `/openapi.json`; the demo CSP intentionally does not allow external Swagger CDN assets.

Run the checks:

```bash
python -m unittest discover -s tests -v
```

## Five-minute demo

1. Select **Manufacturing** and start a session.
2. Load the permitted-task example. Preview the masking: a configured name, email, project and customer are replaced by typed opaque tokens.
3. Run the protected request. The offline provider echoes only transformed text; the gateway restores permitted values locally for this user.
4. Try restricted business content and a credential-like value. Both requests are blocked before the provider call.
5. Switch to **Consulting**. `Project Orion` is blocked under this customer's policy even though it was tokenized under the Manufacturing policy.
6. Switch to the masked-viewer profile. The response remains tokenized. Delete the session to revoke its mappings.
7. Inspect audit evidence: categories and decisions are visible; raw values and mappings are absent.

The offline response is a deterministic echo, not an LLM-generated answer. This deliberately makes the trust boundary visible without API cost or data transfer.

## What works today (shared baseline and V2 additions)

| Capability | Implementation |
| --- | --- |
| Customer policies | Three fictional profiles, loaded from JSON at startup; server-selected from authenticated identity |
| Detection | Selected email/phone/credential patterns and exact customer dictionaries |
| Policy actions | Allow, tokenize, redact or block; overlapping redaction dominates restoration |
| Restoration | User/tenant/session-scoped mappings, encrypted in process memory, 15-minute TTL, explicit session deletion |
| Output checks | Reject known raw sensitive patterns, unknown tokens, out-of-request tokens and malformed tokens |
| Documents | UTF-8 `.txt` and `.md`; no original filename sent to the provider |
| Audit | Bounded, per-user metadata-only in-memory events; audit failure blocks egress |
| Providers | Offline demonstration; optional explicit Anthropic adapter |
| Interface | Local web dashboard and API endpoints |
| Verification | Automated positive/negative tests, API checks, simulated provider contract tests |

## Architecture

```mermaid
flowchart TD
  subgraph B[Client-controlled application boundary]
    U[User and application] --> I[Authenticate and scope session]
    I --> P[Apply customer policy]
    P --> G[Final outbound check]
    P <--> V[Scoped encrypted mapping store]
    R[Inspect response and restore] <--> V
    R --> U
    P --> A[Metadata-only audit]
    G --> A
  end
  G --> M[Replaceable provider adapter]
  M --> R
```

`gateway/core.py` contains the policy pipeline and adapter interfaces. `gateway/providers.py` contains the optional live integration. `gateway/app.py` binds authentication to customer policies. The UI does not get to choose a tenant by adding a request field. It can select the demo mode per request; production requires server-enforced mode authorization.

## Reuse for another customer

1. Create a policy JSON using the existing schema: tenant, name, version and literal rules.
2. Map a server-configured identity to that tenant. Do not accept tenant claims directly from prompt data.
3. Add customer-approved synthetic/labeled test cases and evaluate the detector against the required data categories.
4. If needed, implement the `Detector` interface using an in-boundary detector such as Presidio. A detector must return validated spans and actions; changing it requires regression and performance evaluation.
5. Implement the `Provider` interface for another approved provider. It receives only transformed text. Run the same egress and output tests against the adapter.

Sharing the core is not proof of production multi-tenancy. I would begin with separately deployed customer instances, then make a separate decision about a hosted multi-tenant offering.

## Optional live Claude integration

The adapter is implemented and tested with a simulated HTTP transport. It has **not** been tested against a live model in this project. No real provider call was made during development verification.

For a controlled synthetic-data trial, explicitly set these environment variables in your local shell or secret manager:

| Variable | Value |
| --- | --- |
| `AI_GATEWAY_LIVE` | `1` |
| `ANTHROPIC_API_KEY` | Your approved API credential |
| `ANTHROPIC_MODEL` | The exact model ID available to your account |
| `AI_GATEWAY_IDENTITIES` | JSON object mapping unique tokens of at least 32 characters to `{ "tenant": "manufacturing", "user": "owner", "can_restore": true }` |

Do not commit credentials. Live mode refuses the default demo identity configuration. Confirm billing, feature/model retention and the approved processing boundary before enabling it. The prototype's limited detector is unsuitable for unreviewed customer data even in live mode.

## Limits I would address before a customer pilot

- Only an optional local Presidio Analyzer adapter; no validated general name/entity model, semantic confidentiality classifier, broad language support, comprehensive financial identifiers or guaranteed leakage detection.
- No native Claude browser/desktop interception, endpoint enforcement, connector/RAG integration or direct-access bypass prevention.
- No PDF, OCR, images, Office documents, rich-content redaction or file reconstruction. Text is limited to 50,000 characters; UI files to 50 KB.
- No durable audit, external key manager, SSO, enterprise authorization, production rate limits, distributed store, high availability or compliance certification.
- Tokens are process-local. Restart loses mappings and audit events. Encryption does not protect raw values while they are being processed or against compromise of the running application.
- Session cleanup is opportunistic on vault operations; a background retention/deletion service is a production requirement.
- No agent tools or multi-turn conversation store. Each submitted text is a complete independent request; resubmitted restored text is scanned again.
- The provider can still infer sensitive facts from context or emit identifiers the limited detector misses. Tokenization is not anonymization.
- A fixed allow/deny pattern is not a general prompt-injection defense.
- Provider calls use connection/read timeouts, but this demo has no end-to-end job cancellation or production queue.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DEMO.md](docs/DEMO.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

## Ownership

Copyright (c) 2026 Abhilash Agarwal. All rights reserved. No open-source license is granted at this stage; licensing and customer reuse can be decided separately. Dependency licenses remain their respective owners'.

## Reference documentation

- [Anthropic Messages API](https://platform.claude.com/docs/en/api/messages)
- [Anthropic API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)
- [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/first-steps/)
- [Cryptography Fernet](https://cryptography.io/en/latest/fernet/)
- [HTTPX timeouts](https://www.python-httpx.org/advanced/timeouts/)
- [Presidio](https://presidio.dataprivacystack.org/) - optional local Analyzer REST adapter; service not run in validation

Design references were reviewed on 29 December 2026. Dependency versions are pinned to the environment used for local validation; production adoption requires its own dependency and security review.

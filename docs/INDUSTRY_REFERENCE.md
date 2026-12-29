# Industry reference and evaluation strategy

**Abhilash Agarwal | 29 December 2026**

## Why I built this prototype

AI data protection is an established enterprise problem. I am not trying to replace mature DLP products. My starting point is to reuse proven detection, gateway, identity and storage controls wherever possible, and build only the missing policy and adapter layer. The important design question is where raw data is first processed and whether the complete outbound representation can be inspected before it crosses the approved boundary.

## Landscape (documentation-based review)

These offerings are complementary or adjacent, not necessarily equivalent substitutes. No vendor trial, comparative benchmark, pricing analysis or certification has been performed.

| Offering/category | Documented capability | What I would verify |
| --- | --- | --- |
| [Microsoft Purview](https://learn.microsoft.com/en-us/purview/ai-other-apps) | Supported browser paste/upload warnings and blocking | Endpoints, application surfaces, bypass and whether required transformation is supported |
| [Anthropic inference hooks](https://platform.claude.com/docs/en/manage-claude/inference-hooks) and [beta file checks](https://platform.claude.com/docs/en/manage-claude/inference-hooks-file-checks) | Pre-inference allow/deny and documented file checks | Content has reached provider infrastructure; not equivalent to pre-provider transformation; actual tenant and surfaces |
| [Cloudflare AI Gateway DLP](https://developers.cloudflare.com/ai-gateway/features/dlp/) | Request/response flag or block | Approved raw processor, coverage, buffering overhead and restoration |
| [Kong AI Custom Guardrail](https://developer.konghq.com/plugins/ai-custom-guardrail/) | External HTTP guardrail integration | Gateway location, complete payload, policy behavior and supported edition |
| [Google Sensitive Data Protection](https://docs.cloud.google.com/sensitive-data-protection/docs/inspect-sensitive-text-de-identify) | De-identification and reversible cryptographic transformations | Processing boundary, key ownership, scope and cost |
| [Amazon Bedrock Guardrails](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-sensitive-filters.html) | Sensitive information filters, anonymization/blocking and custom regex | Approved models/routes, processing and supported features |
| [Limina / Private AI](https://docs.private-ai.com/latest/reidentify-text) | Entity removal and re-identification | In-boundary deployment, supported formats, authorization and confidentiality coverage |
| [Presidio](https://presidio.dataprivacystack.org/) | Extensible detection/anonymization | Domain-specific detection, accuracy, language coverage, parsing and operations |

## Direct architectural alternatives

- [LiteLLM + Presidio](https://presidio.dataprivacystack.org/samples/docker/litellm/) documents end-to-end masking and restoration. I would reuse the gateway and authorized local detector capabilities instead of building another general LLM router.
- [PrivAiTe](https://github.com/crp4222/PrivAiTe) and [MaskFlow](https://github.com/maskflow/maskflow) document self-hosted reversible masking proxies. Their licensing, deployment, maturity and control coverage need evaluation.
- [LiteLLM Enterprise](https://docs.litellm.ai/docs/enterprise) has commercial features. Verify exact licenses and features before packaging or redistribution. [Presidio](https://presidio.dataprivacystack.org/project_transition/) remains MIT-licensed.

I prefer an independent policy wrapper over maintaining a fork. The value hypothesis is configurable domain classifications, safe restoration, customer deployment and evidence packs; these are not unique claims. The V2 path implements real loopback service adapters and an offline context-policy example; see [advanced mode](ADVANCED_MODE.md). No vendor benchmark is asserted.

## Decision strategy

- **Reuse:** establish whether existing enterprise controls can satisfy every required route and policy.
- **Buy:** evaluate a qualifying commercial product if it meets raw processing, coverage, restoration, operational and commercial needs.
- **Hybrid (my default starting point):** integrate existing DLP/detection, identity, runtime and key management; build application policy, adapters and evidence where needed.
- **Custom:** implement a verified gap only after evaluating alternatives. Maintain it explicitly.

Hard gates include approved raw-data processing; full supported egress coverage; correct mandatory allow/transform/block behavior; applicable access and restoration rules; failure and bypass resistance. A failed gate cannot be compensated by cost. Compare qualifying candidates using actual integration effort, license/consumption, model charges, support, operations and cost per successful task.

## Standards and evidence

This is design alignment, not a claim of compliance or certification. Scope, applicable laws, risk acceptance and assessment belong to the deploying organization.

| Reference | Control intent | Evidence to produce |
| --- | --- | --- |
| [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework) and [GenAI Profile](https://doi.org/10.6028/NIST.AI.600-1) | Govern, map, measure and manage risks | Use-case inventory, risk register, sealed evaluation, accountable release and rollback |
| [OWASP LLM02:2026](https://genai.owasp.org/llm2026/llm022026-sensitive-information-disclosure/) | Minimize sensitive disclosure | Egress capture, leak tests, raw-log review |
| [OWASP LLM01:2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) | Untrusted inputs and least-privilege tools | Adversarial tests, authorization review |
| [ISO/IEC 27001:2022](https://www.iso.org/standard/27001) | Risk-based information security management | Access, key, incident, supplier and risk-treatment records |
| [ISO/IEC 42001:2023](https://www.iso.org/standard/42001) | AI management system and lifecycle | AI impact, ownership, change and monitoring records |
| [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final) | Explicit authorization, least privilege | Identity, workload and source ACLs, bypass and isolation tests |

## Evaluation protocol

1. Agree data classes, languages, supported file types, task utility and allowed processing boundaries. Use approved synthetic or permitted labeled data, separate tuning from sealed source families, and record candidate versions and hardware.
2. Compare qualifying options on the same policy/workload. Capture final serialized outbound payloads (including history, documents, filenames, tools and retries where in scope). Test alternate encodings, new identifiers, contextual confidentiality, and mandatory blockers.
3. Measure precision and recall per class, sample counts and uncertainty, severity of misses, and task utility. Required precision, recall and latency are deployment-specific targets, not universal standards. No observed canary leak is not proof of no leakage.
4. Test unauthorized restoration, isolation, expiry, policy changes, parser/vault/audit failures and direct egress bypass. Fail closed where required. Test native application routes separately.
5. Measure p50/p95 gateway overhead, concurrency, throughput, and cost per successful task. Record approved processors, limitations and test artifacts. Reject any hard-gate failure before ranking alternatives.

## Current maturity and next steps

This local prototype demonstrates configuration, selected text-pattern detection, blocking/tokenization/redaction, a provider adapter, scoped in-memory mappings, an offline echo, a simulated Claude HTTP contract, and metadata-only in-memory audit. The original suite passed 39 automated mechanics tests; with V2 the suite has 53, including simulated HTTP contracts and runtime switching. It is not a test of detection accuracy or live model behavior. Supported documents are UTF-8 text and Markdown.

The next steps are an evaluated contextual detector, complete payload and document handling, enterprise identity, durable protected mapping/audit, deployment isolation, live approved provider validation and independent evaluation. Native application enforcement, OCR, broad multilingual detection and a multi-tenant hosted offering remain separate work. Reuse policy interfaces, provider adapter contracts, deployable templates and evidence packs, rather than building a general-purpose DLP suite.

All references above are public documentation reviewed on 29 December 2026; confirm product scope, availability, support and terms for the actual environment.

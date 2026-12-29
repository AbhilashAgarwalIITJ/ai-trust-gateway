# From prototype to repeatable delivery

I would progress through evidence gates instead of expanding the prototype in every direction at once.

| Stage | Deliverables | Evidence to move on |
| --- | --- | --- |
| Current local prototype | V1/V2 switch, context pack, scoped tokens, offline providers and optional real local service adapters | Automated tests and visible outbound payload |
| Open-source stack evaluation | Access map, trust boundary, licenses, actual Presidio/LiteLLM trial, data classes and labeled corpus | Feasible interception and agreed business task |
| Controlled pilot | Enterprise identity, evaluated detector, text-native PDF parser, durable audit, client key/store integration | Per-class detection/utility results, egress checks and authorization tests |
| Production readiness | Threat model, security review, network controls, resilience, monitoring, recovery and support | Client security/UAT acceptance and operations handover |
| Reusable delivery accelerator | Policy templates, deployment automation, provider adapters and regression packs | Repeatability across distinct customer scenarios without data or policy leakage |

Later options: OCR and image handling, language packs, RAG/connector interception, controlled tool execution and a policy-review interface. A multi-tenant SaaS product needs a separate commercial and isolation design; this prototype is not that product.

## Measure the right things

- Protection: entity recall/precision by class, critical scenario misses and residual risk.
- Utility: completion rate and manual correction time on business tasks.
- Operations: added p95 latency, failures, queue pressure and recovery time.
- Economics: cost per successful task and deployment effort per customer.

I would not report the unit-test pass count as a detector-accuracy score.

# My design decisions

I want the protection decision to happen before a model provider receives the payload. That is why I put policy enforcement in the application's outbound path rather than rely on a system prompt asking the model to protect sensitive data.

## Boundaries

| Boundary | Prototype behavior | Production decision |
| --- | --- | --- |
| Identity to tenant | Bearer token maps to a server-side Principal | Integrate enterprise SSO and validated workload identity |
| Customer policy | Static startup JSON; strict schema and literal rules | Reviewed versioned policy changes with rollout and rollback |
| Detection | Known patterns and client dictionaries | Add evaluated PII/contextual detectors and coverage scorecards |
| Mapping | Established Fernet implementation; values encrypted in memory | Client key management, scoped persistent vault and audited access |
| Egress | Provider receives only sanitized string after residual scan | Network-enforced route; complete payload including files, history and tools |
| Restoration | Only current-request tokens for the same user/session; viewer stays masked | Data-level permissions and destination-aware release checks |
| Audit | Per-user metadata only; pre-send audit failure blocks | Durable sink, retention, access controls and tamper-evident records |

## Why I keep the model out of access control

The model sees opaque tokens, not a token-to-value mapping. It cannot request arbitrary restoration through an endpoint. The gateway restores only tokens issued in the current request's authorized context. A token from an earlier request, another user or another tenant is rejected.

The prototype's `can_restore` flag is coarse. A production system needs record/field authorization, role changes and destination policies. No claim of enterprise authorization is made here.

## Why the default provider is offline

The first demo should prove the boundary, policy and lifecycle. An echo provider makes those mechanics inspectable. A live model is an optional adapter, not a prerequisite to demonstrating the security flow. The test suite uses an HTTP transport substitute to validate the API request contract without sending data externally.

## What detection does not prove

Selected pattern matches cannot establish that a document has no sensitive meaning. A strategy paragraph can remain confidential after all names are removed. This MVP only blocks explicitly configured phrases. I would evaluate an in-boundary classifier and client data labels on representative examples before extending the claim to business confidentiality.

## Failure behavior

Detector, mapping and pre-send audit failures prevent any provider call. A provider error returns a fixed code and never triggers an unmasked retry. An output failure withholds the response; it cannot undo an already-completed provider call. This distinction should stay visible in incident reporting.

## Deployment limits

Run as a single local process on loopback with synthetic input. The default demo credentials are intentionally public. Host-header checks and no-store responses are useful local safeguards, not an internet-facing security architecture. A production deployment needs body-size enforcement before buffering, TLS, rate limits, private service topology, durable state and observability review.

Native Claude access is a separate integration problem. A provider-side inference hook that runs after provider receipt does not implement client-side pre-provider masking. This repository does not claim to intercept native Claude.

## V2 independent wrapper

See [runtime modes](ADVANCED_MODE.md). The authenticated request selects V1 or V2 per request. Both paths use the same customer policy, token vault and audit. V2 adds selected context patterns and an optionally configured local Presidio Analyzer, then applies wrapper-owned masking and checks before optionally routing only transformed text through an approved local LiteLLM proxy. Failures are closed; the offline default uses no external service. Server-side production route authorization is necessary to prevent a basic-mode bypass.

# My walkthrough

## Opening - 30 seconds

"I have separated the customer's policy from the reusable gateway. The first thing I want to show is exactly what the model provider receives. I am running this with synthetic data and an offline provider so we can inspect the boundary clearly."

## Walkthrough - 4 minutes

| Step | Action | Point to make |
| --- | --- | --- |
| 1 | Manufacturing profile; start session; permitted task; preview | "Identity selects the policy on the server. Names in the dictionary, email, project and customer get scoped tokens." |
| 2 | Run protected request | "The provider only sees this transformed text. Authorized restoration happens locally afterward." |
| 3 | Restricted-content example | "Some information should be blocked, because changing entity names does not remove its confidential meaning." |
| 4 | Consulting profile, new session, Project Orion | "The same core now applies a different customer rule. This is the reuse point." |
| 5 | Manufacturing masked viewer, new session | "Restoration is an application permission, not a model instruction." |
| 6 | Audit panel and delete mappings | "I retain decisions without retaining raw prompt values in the audit. Session expiry and deletion control the mapping lifecycle." |

## Explain the current limits - 30 seconds

"This is an architecture demonstration with tested enforcement mechanics, not a production DLP claim. The detector is intentionally limited. For the client pilot, I would add the agreed document types and evaluated detectors, integrate enterprise identity and audit, and test the actual access path."

## Close - 30 seconds

"The immediate customer use case gives us a concrete pilot. If that proves useful, the policy model, provider adapters, test harness and deployment pattern can become reusable assets for further engagements. I would make that investment after we have evidence from the first deployment."

## Questions to be ready for

- **Why no real model in the default demo?** The boundary can be demonstrated without credentials or external transmission. The Anthropic adapter exists but needs an approved account/model and a separate live test.
- **Can this protect every customer?** The core can be reused; policy, coverage and integration must be validated per customer.
- **Does this cover native Claude?** No. That needs a separate supported pre-provider interception route or a change to the access model.
- **Does it understand arbitrary confidential business text?** No. Today it uses exact policy terms. Contextual classification belongs in the pilot with labeled examples.
- **Why not just buy a tool?** I would evaluate existing client tooling first. The gateway demonstrates the required control contract; it does not predetermine the procurement answer.
- **Where is Presidio?** It is a planned detector adapter, not something already integrated into this version.

## V2 comparison

Select V1 Basic, load the V1/V2 context-detection scenario and run it. Switch to V2 Advanced without restarting and run the same input; compare outbound text and the mode in the audit. Repeat with the confidentiality-block scenario. See [advanced mode](ADVANCED_MODE.md) for actual optional local integration setup.

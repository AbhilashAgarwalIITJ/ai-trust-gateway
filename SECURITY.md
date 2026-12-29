# Security and responsible use

This is a local synthetic-data prototype. Do not expose it to the internet, use its public demo keys with real data, or treat its detector as comprehensive.

The project does not accept arbitrary URLs or tools from the model. The optional V1 live adapter uses a fixed HTTPS endpoint. V2 can call a configured loopback Presidio Analyzer with raw text inside the local boundary, and a configured loopback LiteLLM proxy with transformed text only. Both disable redirects and environment proxies. Advanced live mode requires an explicit non-demo identity; neither live path is enabled by default. Production must prevent user-driven downgrade to basic mode and restrict all direct egress. Review analyzer/proxy logs and telemetry before using any real data.

Raw values necessarily exist transiently in application memory. The process holds its own demo mapping encryption key. A compromised process can access mappings; this design is not a hardware security boundary.

Standard responses and audit records avoid sensitive error details. Infrastructure logs, crash dumps, debugging tools and dependency behavior still require review before any deployment beyond the local prototype.

Please report potential issues privately to the repository owner. Do not put real customer data, credentials or exploitable deployment details in a public issue. No security assurance, regulatory certification or guaranteed prevention of leakage is claimed.

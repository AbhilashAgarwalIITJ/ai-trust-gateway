# Security and responsible use

This is a local synthetic-data prototype. Do not expose it to the internet, use its public demo keys with real data, or treat its detector as comprehensive.

The project does not accept arbitrary URLs or tools from the model. The optional live adapter uses a fixed HTTPS endpoint, disables redirects and environment proxies, and receives transformed text only. It is disabled by default.

Raw values necessarily exist transiently in application memory. The process holds its own demo mapping encryption key. A compromised process can access mappings; this design is not a hardware security boundary.

Standard responses and audit records avoid sensitive error details. Infrastructure logs, crash dumps, debugging tools and dependency behavior still require review before any deployment beyond the local prototype.

Please report potential issues privately to the repository owner. Do not put real customer data, credentials or exploitable deployment details in a public issue. No security assurance, regulatory certification or guaranteed prevention of leakage is claimed.

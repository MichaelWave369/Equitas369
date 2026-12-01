# Threat model

Assets: stakeholder rights, evidence integrity, privacy, dissent, and independent control.

Threats: executive capture, fabricated evidence, model hallucination, biased metrics, conflicts of interest, privacy leakage, coercion, collusion and unauthorized execution.

Current controls: fixed simulation-only output, explicit unknown evidence, hard rights/safety/privacy/non-discrimination gates, deterministic digest and reasons. No integrations or credentials.

Limitations: input states are assertions, not verified facts. A digest is neither a signature nor a durable ledger. No authentication, independent reviewers, fairness certification, privacy store, persistence or legal validation is implemented. Use synthetic, non-identifying evidence only. Future work must distinguish reviewers from proposers and bind review to evidence, policy and proposal versions.


EQ-002 rejects duplicate declared principals/affiliations, proposer-controlled declared seats and stale reviews. Missing or disputed council participation prevents progression. This is structural validation only; synthetic roster and review assertions are unauthenticated and may be fabricated. The council digest is not proof of independent consent.

EQ-003 adds exact integer accounting, constraint diagnostics and revision-bound economic findings. Declared budgets, cohort composition and thresholds remain unverified and can be manipulated; passing arithmetic never establishes stakeholder fairness. Noncash compensation and omitted obligations are out of scope. Do not supply real payroll data or execute modeled allocations.

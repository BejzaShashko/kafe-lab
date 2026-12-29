---
name: code-review
description: Review a KAFE LAB change or pull request for specification fidelity, correctness, security, edge cases and regression coverage. Use for assessment without editing unless fixes are requested.
---

# Review a change

1. Read `AGENTS.md` and the requested diff with its surrounding code. Trace each changed flow from request and permissions through persistence to the response. Compare with `docs/plan.md`, `docs/erd.mmd`, `docs/class-diagram.puml` and the relevant story, process, report or mockup.
2. Check keys, nullable and unique links, service responsibilities, transaction boundaries and migration effects. Identify undocumented schema changes and disagreements with the source. Inspect ORM joins for missed rows, double counting or repeated queries.
3. Check authorization, cart ownership, login session rotation, CSRF, input validation, escaping, parameterized queries and safe errors. Look for secrets, personal data, card handling, dangerous CSV cells and untrusted payment outcomes.
4. Exercise relevant failure paths. Consider competing stock updates, a stale or repeated recommendation, dismissal, an existing account cart, payment retry, duplicate shipment creation, CSV replay, the third failed delivery and terminal states. Verify order-line recommendation attribution and totals. Check cancelled sales, missing baselines and zero denominators.
5. Map the change to acceptance tests in `docs/user-stories.md` or the appropriate report and screen. Run focused tests, `python manage.py check` and `python manage.py test` in the virtual environment when available. Use a disposable PostgreSQL database for ORM tests. Distinguish missing coverage from a demonstrated defect.
6. Report actionable findings in severity order with file and line, trigger, impact, evidence and a proposed fix or regression test. Separate open specification questions and unrun checks. If there are no findings, state that and identify residual risks.

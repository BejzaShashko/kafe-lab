---
name: implement-feature
description: Implement an approved KAFE LAB feature or bug fix using test-driven Django development. Use for behavior changes, not documentation-only work or review.
---

# Implement a feature

1. **Identify the specification.** Read `AGENTS.md`, `docs/plan.md`, `docs/erd.mmd` and `docs/class-diagram.puml` from the project root. Locate the relevant scenarios in `docs/user-stories.md`, the recommendation flow, reports or matching mockups. State the actor, trigger, data affected and expected outcome. Flag gaps or conflicts before relying on an assumption.
2. **Write a failing test.** Translate each applicable Given/When/Then into a Django test. Use the existing test layout, fictitious fixtures and the virtual environment. Choose SimpleTestCase for database-free behavior, TestCase for persistence and TransactionTestCase for locking or commit behavior. Exercise denied access and relevant boundary conditions. For a bug, reproduce it first.
3. **Confirm the failure.** Run `python manage.py test <test_label> -v 2` with the actual dotted test label. Check that the assertion fails for the missing behavior. Resolve environment or fixture errors separately. Use a disposable PostgreSQL database for database tests.
4. **Implement the smallest complete change.** Follow the source keys, service responsibilities and UI language. Validate input and permissions before writes. Preserve data origin and transaction boundaries. Document and explain any necessary model deviation. Keep unrelated features and deployment out of scope.
5. **Rerun and fix.** Repeat the focused test, inspect failures and fix the cause. Run `python manage.py check` and `python manage.py test`. For model changes inspect the migration and run `python manage.py makemigrations --check --dry-run`. Compare changed screens with the supplied mobile mockups. Never weaken an acceptance assertion to obtain a pass.
6. **Close the loop.** Summarize files, scenarios exercised, configuration or migration changes, actual outcomes and remaining blockers. Distinguish skipped checks from passing ones.

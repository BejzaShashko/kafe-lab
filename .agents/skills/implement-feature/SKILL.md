---
name: implement-feature
description: Implement a new feature or fix an existing issue in Kafe Lab using test-driven development.
---

# Implement a feature

## 1. Review requirements

- Read `AGENTS.md` for project conventions.
- Check the relevant acceptance criteria in `docs/user-stories.md`.
- Refer to the database diagram and mockups when needed.

## 2. Write tests

- Create or update Django tests for the expected behaviour.
- Include relevant edge cases.
- Run the tests and confirm that they fail for the expected reason.

## 3. Implement the functionality

- Follow the existing project structure.
- Implement the required behaviour.
- Validate user input and permissions.
- Keep the interface consistent with the existing design.

## 4. Verify the implementation

Run the following commands:

    python manage.py check
    python manage.py test

Fix any failing tests and verify that existing functionality
still works.

## 5. Summarize changes

List the modified files, implemented functionality and test results.
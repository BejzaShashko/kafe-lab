---
name: code-review
description: Review code changes in Kafe Lab for correctness, security and consistency with project requirements.
---

# Code review

## Review checklist

### Functionality

- Check whether the implementation meets the requirements.
- Compare the behaviour with the relevant user stories.
- Check edge cases and error handling.

### Code quality

- Follow the conventions defined in `AGENTS.md`.
- Check for duplicated or unnecessarily complex code.
- Verify that variable and function names are understandable.

### Database

- Check relationships and database constraints.
- Verify that changes preserve existing data.
- Check calculations involving prices, discounts and stock.

### Security

- Verify authentication and access permissions.
- Check input validation and cart ownership.
- Ensure that credentials are not stored in the source code.

### Testing

- Check whether the relevant functionality is covered by tests.
- Run the Django checks and automated tests.

    python manage.py check
    python manage.py test

## Review results

List the issues found, their location and suggested corrections.
Include any tests that could not be executed.
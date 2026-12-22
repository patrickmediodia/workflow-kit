# Choosing tests

Start with a concrete failure. What would a user or another component observe?
Check the repository's architecture, test conventions, existing coverage and
constraints such as available services and CI time. Prefer the simplest check
that reliably exposes the failure. Reuse an existing test if it already catches
the problem. If a new fixture, service or tool would help, explain what it
would catch and what it would cost to run and maintain.

These examples are options. Keep the project's required checks,
[risk minimums](risk.md#risk-levels) and [approval gates](approvals.md). No fixed
test mix, coverage target or framework is implied.

| Test | When it helps | Example |
| --- | --- | --- |
| Unit | A rule can fail in isolation. | Check a discount exactly at its threshold. |
| Integration | The failure depends on components working together. | Verify a failed write rolls back the whole database transaction. |
| Contract | A provider and consumer can change independently. | Check that an API still returns the fields its client requires. |
| End-to-end | A critical journey depends on the whole system. | Place an order and find it in order history. |
| Regression | A known defect could return. | Reproduce the input that previously triggered a rounding error. |
| Property-based | A rule should hold across many inputs. | Generate valid records and check that encoding then decoding preserves them. |
| Smoke | A basic check can reveal a broken deployment. | Check that the deployed service starts and answers a health request. |
| Performance | A measurable limit matters under load. | Compare response times at the expected traffic level with the agreed budget. |

Regression describes the purpose of a test. A rounding bug might need only
a unit test. A rollback bug needs a test that exercises the database boundary.
For either fix, check that the test exposes the original failure when feasible
and passes with the fix.

## User interfaces

When a change affects how people interact with a product, consider what could
get in their way. For example, a form can reject an invalid date correctly
and still leave someone unable to finish.

- **Usability (HCI/UX).** Observe representative users completing the form.
  Can they understand the error and correct the date without help?
- **Accessibility.** Check that keyboard users can reach the field and see
  where focus lands. Can screen reader users identify the field and hear
  the error when it appears?
- **Visual regression.** Compare screenshots taken under consistent conditions
  at a narrow screen width. Did a layout change clip the error message?

Automated checks alone cannot establish usability or accessibility. Flag
questions that need human evaluation and distinguish them from observed results.

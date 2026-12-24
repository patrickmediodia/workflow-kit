# Choosing tests

## Where to start

Read only the sections relevant to the failure you want to catch.

- [Test examples](#test-examples) for choosing a check or reusing coverage.
- [Show that a test can fail](#show-that-a-test-can-fail) for behavior changes,
  bug fixes and tests that close a gap.
- [User interfaces](#user-interfaces) for risks to how people use the product.
- [Performance](#performance) for a reported slowdown, an agreed target or a
  likely change in latency, throughput, memory use or responsiveness.

Keep the project's required checks, [risk minimums](risk.md#risk-levels) and
[approval gates](approvals.md). These examples imply no fixed test mix,
coverage target or framework.

## Test examples

Start with a concrete failure. What would a user or another component observe?
Check the repository's architecture, test conventions, existing coverage and
constraints such as available services and CI time. Prefer the simplest check
that reliably exposes the failure. Reuse an existing test if it already catches
the problem. If a new fixture, service or tool would help, explain what it
would catch and what it would cost to run and maintain.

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

## Show that a test can fail

A test that passes whether or not the code works protects nothing. When a test
covers a behavior change or bug fix, or closes a gap, show that it fails
without the correct code and passes with it.

- **Before the change.** Run the new test first.
- **After the change.** In a throwaway copy, undo the change and keep the test.
  One run can cover several tests.
- **New code, or nothing to undo.** In a throwaway copy, plant a small bug in
  the behavior the test covers.

Then check and record the result.

- **Right reason.** The test must fail because the behavior is wrong. Import,
  setup and collection errors and unrelated failures do not count.
- **Safe copy.** Never plant a bug in the working tree or a shared branch, or
  run one against shared services or data. Confirm that the test loads its code
  from the copy and passes there before you break anything.
- **Record.** In the handoff and work record, give the revision, what you undid
  or planted, the test and how it failed.
- **Not feasible.** Say why and what you checked instead, for example when the
  test needs a service you cannot reach.

Changes that keep behavior the same, such as refactors, documentation and
formatting, need no such proof. Writing tests first is a good way to get it but
is not required. No tool or mutation score is needed.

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

## Performance

Measure the affected operation under a representative workload. For a slow
query, compare response times using the same data, concurrency and environment.
The previous revision gives a baseline for detecting regressions. An agreed
budget tells you whether the result meets expectations.

Report the conditions, results and uncertainty. Flag missing measurements
and limit conclusions to the workload you tested.

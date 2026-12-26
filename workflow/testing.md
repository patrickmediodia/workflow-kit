# Choosing tests

## Where to start

No fixed test mix, coverage target or framework is required.

1. Start with a concrete failure that a user or another component would see.
2. Check the architecture, test conventions, existing coverage and limits, such
   as available services and CI time.
3. Reuse a test that already catches the failure. Otherwise, write the simplest
   check that reliably exposes it, at the boundary where it happens.

For a new fixture, service or tool, say what it would catch and what it would
cost to run and maintain.

## Show that a test can fail

When a test covers a behavior change or bug fix, or closes a gap, show that it
fails without the correct code and passes with it. Refactors, documentation and
formatting need no such proof. Test-first and mutation tools are optional.

Get the failure in one of these ways:

- **Before the change,** run the new test.
- **After the change,** undo the change in a throwaway copy and keep the test.
  One run can cover several tests.
- **With new code, or nothing to undo,** plant a small bug in the covered
  behavior in a throwaway copy.

Then:

- **Check the reason.** The test must fail because the behavior is wrong, not
  because of an import, setup, collection or unrelated error.
- **Protect shared work.** Never plant a bug in the working tree or a shared
  branch, or run one against shared services or data. Before you break anything,
  confirm that the test loads its code from the copy and passes there.
- **Record** in the handoff and work record the revision, what you undid or
  planted, the test and how it failed.
- **If it is not feasible,** say why and what you checked instead.

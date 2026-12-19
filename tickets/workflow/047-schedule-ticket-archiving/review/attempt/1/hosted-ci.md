# Hosted checks and publication · Revision 4, attempt 1

[Draft PR #49](https://github.com/patrickmediodia/workflow-kit/pull/49) was verified open, targeting `main` at
`dfacf9aaf1981a9b60f8a08c6e988654e075376b` and closing issue #47. The
reviewed source is `318f0e97b693c017660bf22e0cb2431967ddd1d1`. GitHub reported the
evidence-bearing head `8674ed5b6aba5c56aae224c00fdb6e5579992129` and a clean merge state.
The [review brief](https://github.com/patrickmediodia/workflow-kit/blob/8674ed5b6aba5c56aae224c00fdb6e5579992129/tickets/workflow/047-schedule-ticket-archiving/review.md)
was linked in the PR body.

[Checks run 50502560913](https://github.com/patrickmediodia/workflow-kit/actions/runs/50502560913) passed all five jobs
on that observed PR head, with the last job finishing at 15:06:00 UTC on
2026-12-19.

| Job | Result |
| --- | --- |
| [Ruff format](https://github.com/patrickmediodia/workflow-kit/actions/runs/50502560913/job/155828922363) | Success |
| [Ruff lint](https://github.com/patrickmediodia/workflow-kit/actions/runs/50502560913/job/155828922340) | Success |
| [mypy](https://github.com/patrickmediodia/workflow-kit/actions/runs/50502560913/job/155828922417) | Success |
| [pytest](https://github.com/patrickmediodia/workflow-kit/actions/runs/50502560913/job/155828922450) | Success |
| [Windows filesystem](https://github.com/patrickmediodia/workflow-kit/actions/runs/50502560913/job/155828922308) | Success |

The ticket validator at the observed PR head exited 1 with exactly the
product-owner-authorized omissions from revision 1:

```text
history/1/plan.md#: required file is missing
history/1/plan/technical-plan.json#: required file is missing
```

Publication `headCommit` and the CI binding identify the reviewed source.
This record adds publication evidence to the PR, advancing its literal head.
The current PR checks must pass on that subsequent head before a separate
human merge approval and merge. No archive implementation or cleanup is
included.

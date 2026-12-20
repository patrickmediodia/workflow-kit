# Workflow Kit

Workflow Kit helps coding agents plan changes, verify results, coordinate
reviews and hand work back to you for approval. Its reusable
[AGENTS.md](AGENTS.md) and optional templates work with your existing project
rules and agent host.

## Setup

[Follow the quick start](docs/SETUP.md#quick-start) to verify and adopt the
files in a new or existing project, using Python 3.14.x or manual adoption.
Both methods work offline after the kit is verified.

## Workflow

The orchestrator dispatches fresh workers and checks the evidence at each
gate. Follow the [planning and risk rules](AGENTS.md#plan) and
[review and human approval rules](AGENTS.md#review-and-handoff).

```mermaid
flowchart LR
    Plan["Plan and<br/>assess risk"] --> Implement["Implement and<br/>self-review"]
    Implement --> Verify["Verify the<br/>change"]
    Verify --> Review["Required<br/>reviews"]
    Review --> Gate["Confirm final<br/>risk and evidence"]
    Gate --> Merge["Human approval<br/>and merge"]
    Merge --> Outcome["Confirm and<br/>record outcome"]
```

## First use

Try a small, reversible change using the
[issue template](.github/ISSUE_TEMPLATE/task.md) or your existing work record.
For example, issue #12 might use branch `12-document-cli-help`.

- US-1 — As a CLI user, I want help to describe the supported output formats so
  I can select a valid format.
- AC-1 — Help lists text and JSON as supported formats.
- AC-2 — Help lists only formats the CLI accepts.
- INV-1 — In every valid CLI configuration, the default output format is
  supported.

The following fictional lifecycle illustrates the outputs the orchestrator
should check. The IDs, revisions, worker records and human decisions are
illustrative.

| Stage | Example output | If required evidence is missing |
| --- | --- | --- |
| Dispatch | Planning scope, research requirement, recorded role decisions and verified worker settings | Resolve missing attestation or arrange a manual handoff. |
| Plan | Python 3.14 `argparse` research, US-1 mapped to AC-1 and AC-2, checks for both and INV-1 | Return an unmapped criterion or omitted research requirement to planning. |
| Implement and self-review | Help derives its formats from the parser's accepted choices, with a diff and results by ID | Keep verification pending if the revision or actual diff is unavailable. |
| Verify | Fresh worker runs help, accepted-format, invalid-format and default checks | Record missing or stale evidence as unverified. |
| Independent review | Full base-to-head diff, test evidence, verdict and findings | Keep full review pending until the actual diff is available. |
| Specialist review, if required | CLI compatibility assessment with its own verdict | Keep required specialist review pending if evidence is absent. |
| Fix | Two commits resolve a regression-test gap and an independent default-configuration gap | Keep outstanding blockers open after a partial fix. |
| Recheck | Verified prior review, same base/scope, ancestry and entire intervening diff | Require full review for stale or ambiguous baseline evidence or a changed base. |
| Synthesis, if several reviewers are required | Separate worker reconciles current reports and dispositions | Keep review pending while any required report or finding is unresolved. |
| Final gate | Current checks, final risk and explicit human approval of the reviewed head | Renew affected evidence or obtain current approval before merge. |
| Publication | Authorized issue/PR, current default base and GitHub-recognized closing issues | Stop merge for an unexpected or missing closing issue. |
| Post-merge | Confirm the intended issue is closed on GitHub | Keep completion pending for an open or unverifiable issue. |

[Walk through the CLI example, its handoffs and recovery cases](examples/handoffs/README.md).
The optional examples also include [structured fixture checks](examples/handoffs/README.md#optional-structured-examples)
for contributors. Ask the orchestrator to follow `AGENTS.md` and inspect
the actual diff and evidence using the
[pull request template](.github/pull_request_template.md).

## Resources

- [Workflow rules](AGENTS.md)
- [Worker dispatch](templates/dispatch.md), [handoff](templates/handoff.md) and
  [review](templates/review.md) templates
- [Optional Codex role adapter](adapters/codex/README.md) and
  [acceptance-verification skill](docs/SETUP.md#optional-acceptance-verification-skill)
- [Contributor checks](docs/RELEASING.md#development-checks) and
  [maintainer release checks](docs/RELEASING.md)

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

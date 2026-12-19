# Implementation verification

Source: `318f0e97b693c017660bf22e0cb2431967ddd1d1` (approved plan
revision 4). The direct parent is the published ticket commit `7e28f80`.
The implementation worker `01a289c3-02af-7cd0-b934-62be88a5e5f5`
ran the locked checks on this source. The recorded session metadata identifies
OpenAI, `gpt-6.2-sol`, medium effort. The handoff was recovered after the
worker stopped, using its actual check outputs and direct inspection of the
same source.

## V-001 — Roadmap and links (pass)

The PR #33 and #39 merge commits are present in main's ancestry:
`13d437420e981e6aefd4d11f3bdfc4ce4f48481b` and
`bb7ad32d85fed47e1cd0e2484b5d83875c826ecd`. Their roadmap citations match.
Both checkboxes are checked, the stale open label is removed, the new
unchecked M3-2.6 follows M3-2.5B and precedes checked M3-2.75, and its
backlog link and backlink resolve. The roadmap identifies each prerequisite
benefit, explicitly excludes waiting on M3-3 through M3-5 or M4, and links M9.
The implementation worker reversed just the approved roadmap edits and
compared the result to main byte-for-byte, and compared the unaffected
backlog sections the same way. All existing milestones, order, historical
anchors (including M8) and the complete M3-2.75 item are preserved.
The local links in both docs and the active plan resolve when code blocks
containing proposed relative links are treated as examples.

## V-002 — Eligibility and proposed failure cases (pass)

This is a walkthrough of the documented future behavior, with no archival
code, cleanup or deployment performed.

| Scenario | Required proposal outcome |
| --- | --- |
| Eligible legacy ticket, manually checked | May enter first phase without v1 conversion; all applicable evidence checks still required. |
| Active or unmerged work intended for merge | Retain raw attempts; block cleanup. |
| Verified merge without deployment | No M9 record required; other checks remain required. |
| Abandoned with recorded stop reason | No M9 record required; report availability, summary and applicable checks remain required. |
| Abandoned without stop reason | Block cleanup. |
| Required deployment verified through M9 or documented manual target, result and successful verification | Deployment condition met; other checks remain required. |
| Required deployment missing, incomplete or failed verification | Block cleanup. |
| Unverified or mismatched summary | Block cleanup. |
| Squash-lost, missing or altered report | Block cleanup even if PR merged; require original bytes at cited path in reachable main history. |
| Broken historical link, unresolved pin, mismatched digest or failed validation | Block cleanup. |
| Squash merge preserving evidence | Separate reviewed cleanup PR is still required; prefer merge commits. |
| Structured ticket before closure support | Keep raw evidence intact. |
| Superseded revision with both unused, unpinned outputs absent | Future validator may accept only the pair, retaining and validating earlier records. |
| Superseded revision missing one output, or revision bound to a decision, issue, later gate or attempt | Require full plan; block incomplete output. |
| Structured close with successful full active validation and verified summary bound to final decision, ticket, plan, reviewed source, required approvals, verification and immutable reports | Future closure validator can accept without local raw attempts; reports remain inspectable in Git. |
| Stale summary, wrong source, missing final approval for merged work or broken evidence binding | Reject closure. |

The backlog retains the final plan, final review where produced, approvals,
verification and summary, and requires a summary of outcome, findings and
fixes, gaps and applicable deployment results. Immutable commit-and-path
references and the full pre-cleanup check address AC-002–AC-005 and AC-007.
The group and rename path rules address AC-008. As a concrete check, the
historical `18b357b:tickets/005/implement/attempt-2.json` and current
`tickets/engine/005-workflow-readiness/implement/attempt/2/summary.json`
both hash to
`9633c962ec4215adb428181c16b42ca4b68bcdeaa1220012a738339975d7766e`.
The ticket #42 flat path at `99dba52`, first grouped path at `e6ba1dae`,
and current `tickets/workflow/042-ticket-domains/ticket.json` all resolve and
retain the stable ticket ID. The move map and rename companion are unchanged.

## V-003 — Source scope, evidence and locked checks (pass with exception)

The direct source commit changes exactly `docs/roadmap.md` and
`docs/backlog.md`. `git diff --check 7e28f80..318f0e9` passed. The proposal
explicitly requires separate approval. All existing planning and history
bytes match the publication commit before the implementation evidence.
Retained planning JSON identities, revision numbers and approval pins were
checked for revisions 1–4. The full coverage relations between stories,
criteria, tasks and checks for revisions 2–4 were checked. The issue's active
plan SHA-256 is `de6c4cb9e12afb23446154487a5d417e9c4e76887698a60592930144a0ab289a`.

Before and after the source change, the implementation worker ran
`uv run --locked workflow validate tickets/workflow/047-schedule-ticket-archiving`.
Both runs exited 1 with exactly these diagnostics:

```text
history/1/plan.md#: required file is missing
history/1/plan/technical-plan.json#: required file is missing
```

Revision 1 stopped before creating the two files. The approved revision 4
plan records the product owner's specific publication exception for these
missing files. That exception is a documented limitation and does not turn
the validator result into a successful exit. No other validation error was
reported. The two files remain absent. V-003 passes its expressly scoped
comparison criterion, not a general requirement for zero validation errors.
The current validator was run again during handoff recovery and produced
exactly the same two messages.

Actual locked command outcomes from the implementation worker:

| Command | Result |
| --- | --- |
| `uv run --locked ruff format --check .` | Exit 0, 218 files already formatted. |
| `uv run --locked ruff check .` | Exit 0, all checks passed. |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Exit 0, all checks passed. |
| `uv run --locked python scripts/check_types.py` | Exit 0, no issues found in 37 source files. |
| `uv build --wheel --python 3.14` | Exit 0; wheel built, priming the builder before pytest. |
| `uv run --locked pytest` | Exit 0, 628 passed, 1 skipped (`tests/test_windows_files.py`), 72.89 s. |

The local results apply to the pinned source. Self-review, fresh final
classification, pull request checks and the human merge decision remain
pending.

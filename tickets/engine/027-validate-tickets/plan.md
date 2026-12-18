# M3-2 · Validate structured tickets offline

**Revision 1 · Standard · Awaiting product owner plan approval**

The owner approved the research direction with “Ok, go for it”. This plan
adds a read-only command to check one v1 ticket before handoff. It identifies
broken links across files that individual schemas cannot catch. A valid
record can describe failed work or a pending decision.

The caller supplies the directory. Check the published basename independently
of the parent layout. Keep #25 schemas and examples intact. Defer discovery,
domain grouping, migration, rendering, authority verification and operational
freshness checks. Existing readiness continues to use explicit completed steps.

## User stories

- **US-001** As a ticket author, I want repeatable offline diagnostics that
  locate invalid records so that I can correct a handoff without modifying
  the evidence or supplying results for future stages.
- **US-002** As an implementer, I want to find gaps between stories, criteria,
  tasks and planned checks so that I know which outcomes lack verification.
- **US-003** As a product owner, I want to verify which approved draft became
  the published issue so that I can trace my decision after later edits.
- **US-004** As a reviewer, I want to check each attempt against its retained
  inputs and explicit reuse records so that I can identify stale or
  unverifiable evidence.
- **US-005** As a review coordinator, I want to find missing or mismatched
  reports behind a review conclusion so that I can request the right follow-up.
- **US-006** As a merge approver, I want to check the inputs behind later
  classification, CI, publication and decision records so that I can tell
  which claims apply to the revision under consideration.

## Acceptance criteria

- [ ] **AC-001 (US-001)** `workflow validate TICKET_DIR` checks one explicit
  v1 directory without writes. A draft with ticket.json, six planning files,
  research approval and plan.md passes (exit 0) without issue or later results.
  Check prerequisites of supplied records only beyond that handoff. Invalid
  or unverifiable required inputs exit 1, distinct from usage errors. Repeated
  runs produce identical stderr sorted by relative path and JSON Pointer,
  identifying the reason and offending ID where available. The shared planning
  check can run before rendering without requiring plan.md.
- [ ] **AC-002 (US-001)** Use only packaged Draft 2020-12 schemas and local
  references. Accept schemaVersion 1 with workflowVersion 3. Reject missing
  or unknown schema versions, malformed UTF-8 or JSON, duplicate keys,
  nonfinite numbers, invalid date-times or URIs and unresolved references.
  Reject paths escaping ticket or repository roots, including via symlinks.
  Never execute recorded commands or fetch schemas, Git objects or evidence.
- [ ] **AC-003 (US-002)** Resolve IDs within the applicable revision. Reject
  duplicates within a kind, dangling links, stories without criteria, criteria
  without tasks or checks and any task whose linked checks collectively miss
  one of its criteria.
- [ ] **AC-004 (US-003)** Check effective research approval before requirements
  and plan approval before issue binding or implementation. Reject missing,
  withdrawn or mismatched approvals for those inputs and implementation
  without an issue. Check the published basename against the issue number
  padded to at least three digits and stable slug. Title and plan edits retain
  the draft ID, original issue binding, approved revision and exact plan.md pin.
- [ ] **AC-005 (US-003, US-004)** Resolve commit pins at their historical roots
  and SHA-256 pins against exact retained bytes. Never substitute current files
  for missing history. Carry research approval forward only through an
  explicit reuse record matching ticket, path, source and target revisions,
  both byte digests and an effective original decision. Validated research
  must match except for top-level `planRevision`. Reject missing, ambiguous,
  future or altered inputs. Recheck coverage and require separate approval
  for each revised plan before implementation. Preserve earlier decisions
  and attempts.
- [ ] **AC-006 (US-004)** Check stage-local attempts from 1 against paths,
  ticket, revision, reviewed source and pinned inputs. Reject unknown completed
  tasks, duplicate or unplanned results and incomplete self-review coverage.
  A failed check with evidence is valid data. Reject pass or fail without
  evidence and pending checks or unverified criteria without gaps. A planned
  check alone supplies no result.
- [ ] **AC-007 (US-005)** Accept self-only review, a matching independent
  report or a council brief awaiting reports after the applicable self-review.
  Check roles, criterion coverage and implementation pins. Reject synthesis
  unless it links three distinct council reviewers and every required
  specialist on the same frozen brief and source. Later events leave original
  reports, dissent, gaps and synthesis byte-identical.
- [ ] **AC-008 (US-006)** Check classification attempts, fresh classifiers,
  retry reasons, base, head, policy and cited evidence. Reject unreconciled
  source changes, mismatched CI or publication pins and decisions applied to
  another gate or input. Apply decisions in recorded order. Passing validation,
  reviews, CI and publication grant no human approval or readiness.
- [ ] **AC-009 (US-001–US-006)** Exercise all nine staged examples with retained
  inputs and explicit reuse, plus 43 structural and 13 semantic failures with
  targeted diagnostics through runtime validation. Run the installed wheel’s
  CLI offline outside the checkout against a real temporary Git history.
  Assert success after a plan edit and retry, failure for unavailable history,
  unchanged files and unchanged legacy `status`, `next`, `graph` and
  `completedSteps` behavior.

## Implementation and verification

Each row pairs the implementation task with a required check for all listed criteria.

| Task | Criteria | Planned check |
| --- | --- | --- |
| TASK-001 Package the v1 registry and format validators, add strict parsing, a reusable planning check and the CLI. | AC-001, AC-002 | V-001 Compare repeated output, exit codes including usage 2 and file snapshots. Exercise drafts before and after rendering, malformed input, blocked network, command traps and symlink escapes. |
| TASK-002 Index each revision and trace story, criterion, task and check links. | AC-003 | V-002 Test split coverage, duplicate IDs, missing edges and references valid only in another revision. |
| TASK-003 Resolve pinned inputs and replay approval and publication history. | AC-004, AC-005 | V-003 Test title edits, issue numbers 7 and 1000, withdrawals, missing approvals, changed roots, missing objects and invalid reuse, including reordered research with recomputed hashes. |
| TASK-004 Link attempt directories, implementation summaries, results and self-reviews. | AC-006 | V-004 Exercise retries, skipped numbers, stale pins, missing evidence, duplicate results and documented failures. |
| TASK-005 Check review routes, shared inputs and synthesis. | AC-007 | V-005 Test each route and partial dispatch. Swap briefs, repeat a reviewer, omit a specialist and compare frozen bytes after CI. |
| TASK-006 Reconcile classification, CI, publication and decision inputs. | AC-008 | V-006 Mutate classifier identity, retry reason, head, evidence and gate. Confirm passing CI leaves merge approval pending. |
| TASK-007 Document usage and retention, automate staged regressions and verify the distribution. | AC-001, AC-002, AC-005, AC-009 | V-007 Run the fixture matrix and installed CLI exercise below on the final changes. |

### Retained inputs

Select the active planning root or `history/<revision>/<original-relative-path>`
by the cited revision. Keep stage attempts at their original paths. Resolve
commit-pinned artifacts only from local Git objects at the historical ticket
or repository root. Disable lazy fetching. Fail at the reference when the
object, root or file cannot be verified.

For cross-revision research reuse require a unique `history/reuse.json` entry
with ticket ID, relative path, source and target revisions and both raw
SHA-256 digests. Verify both documents and the effective original decision.
Ignore only top-level `planRevision` when comparing validated research.
Preserve array order. Require identical bytes for literal reuse. Reuse never
creates a decision or authorizes a revised plan.

### Final checks

Run `uv run --locked` with each of `ruff format --check .`, `ruff check .`,
`mypy src tests` and `pytest`. For V-007 exercise all nine stages and all
56 negative cases through production code. In temporary copies replace
illustrative commit pins with real local commits and update dependent pins
before injecting faults. Retain the council planning snapshot under
`history/1/` before overlaying all six revision 2 files. Record research
reuse explicitly and preserve the revision 1 decision.

After review fixes, rebuild the wheel and install it in a clean environment.
Outside the checkout, run its actual `workflow validate` executable offline
on a temporary Git repository through publication, plan edit and retry.
Remove a retained input in a test copy, verify exit 1 and its location,
restore it and verify exit 0. Compare files before and after every run.
Repeat legacy readiness and graph checks. Record commands, revisions,
results and gaps in the handoff.

## Risk and approval gates

Standard fits a compatible optional command. Incorrect diagnostics could hide
stale evidence or block authors, reviewers and future renderer callers.
Rollback removes the command, package data changes and dependencies together.
No ticket migration is needed. Return to planning for Elevated assessment if
the contract breaks, authority changes or operational gates are introduced.

1. Obtain product owner approval of these exact plan bytes before publishing
   the issue. Branch from main for that issue before implementation.
2. Require implementer self-review and one fresh independent reviewer covering
   every criterion, especially path containment, offline Git, schema resolution
   and reuse. No council or specialist is required under Standard.
3. Preserve findings and attempts. Resolve blockers, rerun affected checks
   and renew affected reviews. Require fresh independent final classification
   of the reviewed changes against trusted base policy after fixes. Complete
   any stronger requirements and escalate missed human gates.
4. Link the pull request to the issue, record checks and gaps and require a
   separate designated human merge decision once required evidence is current.

# M3-2.5B · Separate ticket validation policy from reusable file and Git operations

**Revision 1 · Standard · Awaiting product owner approval of this plan**

Approve one reversible change? Maintainers could reuse file and local Git
operations without loading ticket rules. The installed software development
workflow would decide how to validate v1 tickets. Existing Python and CLI
users must see the same results, even when evidence is missing.

## Scope and decision history

The [problem](plan/problem-statement.json) is that shared readers also
decide which ticket, approvals and evidence count. Extracting only the
readers would leave policy in the engine. Moving all the code into the
workflow would force other callers to load its rules.

Use [the merged baseline](https://github.com/patrickmediodia/workflow-kit/tree/5474d50749cb1cc1e7695b69e0c3b5baa01b2245)
at `5474d50749cb1cc1e7695b69e0c3b5baa01b2245`. The earlier
[#29 experiments](../029-m325-research/research.md) predate this tree.
Keep #33’s [two mapped packages](../../docs/design.md#distribution-and-v1-schema-validation),
build backend, workflow inventory and all 17 schemas. Reuse the engine’s
strict JSON parsing, diagnostics and offline registry. Preserve #37’s
argument binding, recursion and dispatch behavior.

On 17 December 2026 the product owner [approved the direction](research-approval.md)
after reading the [research brief](plan/research.md). The [ticket](ticket.json)
pins the reviewed Markdown and the later [transcription](plan/research.json)
in that order. Only the Markdown went to the owner.

- Markdown SHA-256 `9e96e65595a672947b9834b3c144817c3691c0a0ec43f9c2b4bbba784d2d3003`
- JSON SHA-256 `f68c3d29d444924b8a25041033a90495f08e48c9ba6e2f98f596c6062e4d4950`

The [technical exploration](plan/technical-exploration.md) found no second
consumer needing plugin discovery. Use ordinary modules in the existing
packages. Exclude plugins, profile and readiness changes, domain lookup,
migration, rendering features and roadmap corrections. Keep all evidence,
ticket formats, validation outcomes and approval authority intact.
Research covered repository code and history. External use of undocumented
imports is unknown. Implementation verification remains ahead.

## User stories

[Story records](plan/user-stories.json)

- **US-001** As a software development workflow maintainer, I want to maintain
  the v1 rules for ticket identity, plan traceability, approvals, attempts and
  review in the installed workflow so that I can audit how a ticket is judged
  without tracing policy through the shared engine.

- **US-002** As a ticket reviewer, I want to have the workflow check historical
  evidence against the cited revision and scope even after a ticket moves so
  that I can trust that missing or ambiguous evidence will never pass on the
  strength of a current file.

- **US-003** As a workflow maintainer, I want to list directory entries, read
  regular files and calculate their hashes within a root I choose so that I can
  check unrelated data without importing ticket rules or reading outside that
  root.

- **US-004** As a workflow maintainer, I want to verify local Git commits, list
  their regular files and read their contents offline so that I can inspect any
  repository layout without loading a ticket workflow or contacting a remote.

- **US-005** As a Python integration maintainer, I want to keep calling
  validate_planning and validate_ticket with their existing inputs and receiving
  the same results and diagnostics so that my integration can still check plans
  before rendering and validate complete tickets afterward without migrating
  data or changing code.

- **US-006** As a CI maintainer, I want to keep the same workflow validate
  output and exit codes for existing tickets, missing evidence and command
  errors so that my checks can still distinguish invalid input from incorrect
  usage and point contributors to the same failures.

- **US-007** As a Workflow Kit user, I want to get consistent validation across
  editable and packaged installs and clear diagnostics when the workflow or its
  contracts are unavailable so that I can identify what to repair while
  continuing to use status, next and graph.

## Acceptance criteria

[Criteria and story links](plan/acceptance-criteria.json)

- [ ] **AC-001 (US-001)** The installed software development workflow owns the
  v1 decisions about identity and publication, planning links, evidence scope,
  approval history, attempts and review. Inspecting the engine reveals no second
  implementation of these rules. Existing v1 schema bytes and ticket inputs need
  no changes.

- [ ] **AC-002 (US-001, US-005)** A published ticket with a mismatched issue
  directory fails validation. A plan can split criterion coverage across checks.
  When several story, criterion or check links are broken, validation reports
  all the same errors in the same order as main at 5474d507.

- [ ] **AC-003 (US-001, US-002)** Replay decisions in recorded order against the
  applicable revision and pinned inputs. A withdrawn research approval cannot
  authorize a subsequent plan. Research reuse accepts a revision-only change
  with correct pins and rejects reordered research arrays even after rehashing.

- [ ] **AC-004 (US-001, US-005)** Full validation accepts a documented failed
  check as a result. It still reports skipped attempts, stale plan pins, missing
  cited results, mixed council providers, invalid classification retries, review
  below the strongest required route and publication evidence for another
  source.

- [ ] **AC-005 (US-002, US-004)** In a real local commit, a ticket pin follows
  the stable ID across a directory move. Exactly one schema-valid matching
  ticket.json must exist. Ignore malformed or schema-invalid candidates, report
  zero or multiple matches, and report unreadable candidate blobs even when a
  readable match exists.

- [ ] **AC-006 (US-002, US-004)** A repository pin reads from the cited tree
  root even when that commit has no matching ticket. For either scope, an
  unavailable commit, tree, regular file or blob produces the existing
  diagnostic at the citation even if the current checkout contains matching
  bytes.

- [ ] **AC-007 (US-002, US-003)** Validate retained plans against their own
  revision directories. Reject redirected history directories, links escaping
  the retained revision, SHA-256 mismatches and retained planning bytes that
  differ from the cited commit, even when the active plan matches.

- [ ] **AC-008 (US-003)** In a clean process without importing ticket validation
  or a workflow package, list sorted entries below a supplied root, read an
  unrelated regular file byte for byte and reproduce its SHA-256. Repeated reads
  within a validation reuse the same bytes. A fresh validation sees later edits.

- [ ] **AC-009 (US-003, US-005)** Reject absolute paths, parent traversal,
  backslash paths and escaping symlinks without reading outside the root. A
  directory or other nonregular file cannot supply file bytes. Validation
  distinguishes an absent optional record from a missing required file and
  reports unreadable inputs at their existing paths.

- [ ] **AC-010 (US-004)** In a clean process without importing ticket validation
  or a workflow package, locate a worktree from a nested directory, verify a
  full local commit ID, list regular files including executables and read their
  committed bytes. Symlinks and submodules do not count as regular files.

- [ ] **AC-011 (US-004, US-002)** Abbreviated IDs, non-commit objects, missing
  repositories, unavailable Git and timeouts cannot verify evidence. Preserve
  the existing timeout and isolation from inherited Git settings and replacement
  objects. No lookup prompts, contacts a remote or fetches missing objects.

- [ ] **AC-012 (US-005)** Existing calls to
  workflow_kit.ticket_validation.validate_planning(directory: Path) and
  validate_ticket(directory: Path) return sorted, deduplicated tuples of the
  same Diagnostic type. Compare paths, escaped pointers and reasons with
  5474d507 across valid and invalid v1 fixtures. Leave inputs unchanged and
  never execute recorded commands.

- [ ] **AC-013 (US-005, US-001)** Without a required rendered-plan pin,
  validate_planning accepts an otherwise complete handoff before plan.md exists.
  validate_ticket reports the missing plan. With the plan present, invalid later
  attempts fail full validation without changing planning results.

- [ ] **AC-014 (US-005)** Existing imports of TicketContext and check_planning
  continue to work. The existing check_pins call cases retain their positional
  and keyword binding, nested revision propagation, recursion depth and
  dispatch. Malformed calls still fail before pin reads.

- [ ] **AC-015 (US-006)** Compare workflow validate with 5474d507 for identical
  inputs. Valid tickets exit 0 silently. Invalid JSON, broken links and
  unverifiable evidence exit 1 with empty stdout and identical stderr ordered by
  relative path and escaped JSON Pointer, including reasons. Missing command
  arguments retain usage output and exit 2.

- [ ] **AC-016 (US-007, US-005, US-006)** Outside the checkout, editable
  installs, direct wheels and wheels built from a source distribution produce
  the same Python results and CLI output and exits as the source baseline for
  valid and invalid tickets, including a revised plan and a retry.

- [ ] **AC-017 (US-007, US-005, US-006)** A missing workflow package or required
  workflow module, unreadable schema, broken unused schema reference or missing
  required format yields installation diagnostics identifying the fault before
  ticket reads. Both validators and the CLI remain callable. Retrying after a
  failed contract load in the same process succeeds once repaired.

- [ ] **AC-018 (US-007)** With workflow code or contracts unavailable, status
  and next still use explicit completedSteps and graph still renders the
  supplied workflow. Compare output and exit codes with a healthy installation
  on the same inputs.

## Work sequence

The [technical plan](plan/technical-plan.json) has SHA-256
`03d3bcf6c9e9c36b320237bd2e8028d5de0ec76003cab0a0f938cfa6a1f9ac8d`.
After approval and issue binding, capture the baseline and extract each
reader separately. Move policy and switch the adapter together in tasks
004–006. Keep one reviewed change for rollback.

### TASK-001 · Capture current behavior

AC-012, AC-013, AC-014, AC-015 · V-001, V-002

Before moving code, inventory direct callers and capture both Python validators
and workflow validate on identical fixture paths at the pinned merge. Extend the
regression cases in test_ticket_validation.py and test_validation_matrix.py.
Compare each extraction and the final candidate to these results.

### TASK-002 · Extract file operations

AC-007, AC-008, AC-009 · V-003, V-006

In a separately testable commit, extract the path and byte operations from
TicketContext into workflow_kit.files. Resolve paths beneath a supplied root,
list sorted children, read regular files and compute SHA-256. Cache successful
bytes by resolved path for one validation. Let callers select roots, handle
optional absence and place diagnostics.

### TASK-003 · Extract offline Git operations

AC-005, AC-006, AC-010, AC-011 · V-004, V-005

In a second independently testable commit, split LocalGit into
workflow_kit.local_git operations for worktree discovery, full commit
verification, regular path enumeration and committed byte reads. Preserve
NUL-delimited byte paths, modes 100644 and 100755, per-instance object caches,
the scrubbed environment and 30-second timeout. Leave scope and identity with
callers.

### TASK-004 · Resolve historical evidence

AC-001, AC-005, AC-006, AC-007 · V-005, V-006, V-010

Move policy together in the next change. In the workflow, resolve repository
pins from the cited tree root. For ticket pins inspect every regular ticket.json
including at the root. Cache completed searches by commit and stable ID. Require
one schema-valid match and fail if any candidate cannot be read. Check retained
bytes under their own revision against applicable pins and commits. Report
failures at the citation without checkout fallback.

### TASK-005 · Move ticket rules

AC-001, AC-002, AC-003, AC-004, AC-013 · V-002, V-007, V-008, V-010

Move context, planning, approvals and attempts into sibling workflow modules.
Keep publication identity, cross-record coverage, chronological approval replay,
withdrawal and research reuse together with revision binding. Retain and
validate every attempt, including evidence links, provider consistency,
classification retries, strongest route, CI, publication and merge decisions.
Keep planning separate from full validation.

### TASK-006 · Switch the public adapter

AC-001, AC-012, AC-013, AC-014, AC-015, AC-017, AC-018 · V-001, V-002, V-010, V-011

Switch workflow_kit.ticket_validation in the same change. Keep
validate_planning(directory: Path) and validate_ticket(directory: Path). Check
the entire v1 registry before lazily importing required workflow modules and
before ticket reads. Translate only known missing workflow modules to
installation diagnostics. Use workflow-local contracts and generic engine
diagnostics without importing the adapter back. Re-export TicketContext and
check_planning from their old modules and move check_pins intact to preserve
dispatch and stack depth.

### TASK-007 · Verify installations

AC-001, AC-016, AC-017, AC-018 · V-009, V-010, V-011

Extend installation and distribution tests in clean environments. Keep package
initializers and unrelated CLI paths free of policy imports. Retain only
successful registry loads across calls. Document the module boundary and the
verified installation matrix in the handoff.

### TASK-008 · Review and publish

AC-001–AC-018 · V-012

Follow Standard with verified worker assignments. Record changes, checks and
implementer self-review by attempt. Obtain one fresh independent review of all
criteria. Preserve findings, fix blockers and renew affected evidence. After
fixes a fresh classifier evaluates the final base-to-head diff against trusted
base policy, approved risk and review evidence at low effort, then a different
fresh worker at medium if uncertain. Keep gaps pending and complete any stronger
route. Publish a PR targeting main with the closing issue reference, checks and
gaps. Require current CI and separate designated human approval before merging
through the PR.

## Planned verification

Record actual results separately for each attempt.

**V-001 (AC-012, AC-015)** Compare sorted, deduplicated Diagnostic tuples of the
same type, including relative paths, escaped pointers and exact reasons. Compare
CLI streams and exits for silent success (0), invalid JSON, broken links and
missing evidence (1, empty stdout), and missing arguments (2, usage). Hash
inputs before and after and use a sentinel to detect execution of recorded
commands.

**V-002 (AC-013, AC-014)** Before rendering with no required plan pin, expect
planning success and a missing plan.md in full validation. Add the plan and an
invalid later attempt and require only full validation to fail. Run the original
direct imports and check_pins positional, keyword, nested revision, depth,
dispatch and malformed-call tests. Invalid arguments must fail before reads.

**V-003 (AC-008, AC-009)** Block ticket and workflow imports in a fresh process.
List unrelated entries in order, verify exact bytes and SHA-256, edit the file
and compare cached and fresh reads. Reject empty, absolute, parent and backslash
paths, escaping links and nonregular files before reading. Compare optional
absence, required absence and access errors at their original paths.

**V-004 (AC-010, AC-011)** With the same import restrictions, discover a nested
worktree and read ordinary and executable blobs from a real commit. Exclude
links and gitlinks. Test short IDs, non-commits, missing repositories, missing
Git and timeout. Check command arguments, environment and replacement isolation.
Trap remote access, prompts and lazy fetches.

**V-005 (AC-005, AC-006)** Replay the real Git matrix with moved, absent,
duplicate, malformed and schema-invalid candidates. An unreadable candidate must
fail even alongside a match. Verify repository pins without a ticket. Remove
commits, trees, regular paths and blobs separately while leaving matching
checkout bytes. Compare exact citation diagnostics for both scopes.

**V-006 (AC-007)** Test valid history then redirect history directories, link
outside a retained revision within the ticket, corrupt hashes and substitute
retained bytes that differ from the cited commit while the active plan matches.
Require the baseline rejection for each mutation.

**V-007 (AC-002, AC-003)** Reject a wrong published directory, accept split
check coverage and compare all simultaneous story, criterion and check errors in
order. Replay approval before and after withdrawal. Accept correctly pinned
revision-only research reuse and reject array reordering after rehashing.

**V-008 (AC-004)** Replay test_attempts.py through a retry. Accept a recorded
failed result. Reject skipped attempts, stale plan pins, missing cited results,
mixed providers, invalid classifier retries, insufficient review and publication
for a different source. Compare the ordered errors and merge evidence decisions.

**V-009 (AC-016)** Outside the checkout compare editable, clean wheel and
sdist-built wheel installs to the source baseline. Run both APIs and the CLI on
valid and invalid fixtures including a revised plan and retry. Compare
diagnostics, output and exits.

**V-010 (AC-001)** Inspect both package trees, imports and built archives.
Confirm a single workflow implementation of v1 decisions, generic readers
independent of ticket code, unchanged package mapping and byte identity for all
17 schema files. Validate unmodified v1 fixtures.

**V-011 (AC-017, AC-018)** Extend test_schema_installation.py to remove the
package and each required module individually, make a schema unreadable, break
an unused reference and remove a required format. Both APIs and CLI must
identify installation faults before ticket reads. Propagate unrelated import
failures. Repair failed contracts and retry in process. Compare status, next and
graph output and exits with healthy installs using identical explicit inputs.

**V-012 (AC-001–AC-018)** Check both packages and prime the isolated wheel
builder before pytest. Record results for the reviewed source and verify
hosted checks on the PR head.

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

## Risk and rollback

[Risk assessment](plan/risk-assessment.json) · **Standard**

Selecting the wrong historical ticket or falling back to current files could
make unverifiable evidence pass. A misplaced import could prevent installed
users from running even status, next or graph.

The new reusable readers and changes to executable validation and import paths
exceed Lightweight. Standard covers this bounded addition within the existing
packages. The workflow takes ownership of code while the same people retain
approval authority. The design preserves read boundaries, offline operation,
deployment and validation outcomes. No breaking change, operational impact,
severe consequence or irreversible action is planned. Block on any parity
failure. Return to planning for any intended outcome change or material scope
change. Breaking compatibility, changing operations or transferring authority
requires at least Elevated with council, applicable specialists and synthesis.
Severe or irreversible impact requires Critical with specialist review, explicit
human approval before action and independent verification.

Revert M3-2.5B as one change and rebuild the distribution. Keep the package
mapping from #33 and the call behavior from #37. No ticket migration or evidence
rewrite is needed.

## Approval and handoff

Follow the [workflow](../../docs/workflow.md), [worker assignments](../../AGENTS.md#worker-role-assignments)
and [v1 evidence conventions](../../workflows/software-development/schemas/v1/README.md).
The host coordinates separate workers and verifies provider, model and
effort for each dispatch. Keep any setting gap pending for verified handoff
or a recorded exception from the designated human.

1. **Plan approval is next.** Record the product owner’s decision against
   the exact bytes of this revision. Only after approval may a publication
   worker use `gh` to open the issue with this title, scope, stories and
   criteria including failures. Bind the assigned number and approved plan,
   retain the draft ID and slug, and use the padded issue directory.
   Branch from `main` before implementation.
2. **Standard review.** Keep each implementation summary, deviations, check
   results and self-review from attempt 1 onward. One fresh independent
   reviewer covers all 18 criteria, especially historical evidence and
   import failures. No specialist or council is required at this profile.
   Resolve blockers and renew affected checks, reviews and approvals.
3. **Final classification.** After fixes, give a fresh independent worker
   both commits, the full diff, trusted base policy, approved risk, criteria,
   findings and remediation evidence. Start at low effort. Record uncertainty
   and retry at medium with a different fresh worker if needed. Preserve
   attempts, reasons, elapsed time, reported tokens and cost, using
   `unavailable` for missing values. Keep missing inputs or unresolved
   uncertainty pending. Escalate missed gates or exhausted attempts.
   Complete any stronger route and reassess with current evidence.
4. **Merge approval remains separate.** A publication worker uses `gh` for
   the PR to `main` with `Closes #N` using the assigned number, checks and
   gaps. Present current classification and evidence after required coverage
   and CI pass. Record the designated human’s explicit approval for the
   reviewed source before merging through the PR.

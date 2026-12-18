# M3-2.75 · Group tickets by primary domain and find them by issue number

**Revision 4 · Elevated · Awaiting product owner plan approval**

The owner requested a one-time shorter name for #42 after the
[five approvals for revision 3](review/attempt/3/synthesis.md). They cover
the previous candidate only. The stable-slug rule remains in force for
ordinary publication, title and label changes.

## Decision requested

Approve these exact revision 4 plan bytes and explicitly authorize **one
additional review attempt (4)** for the owner-directed change. Attempt 3
closed with approval. The three-attempt limit stops automatic retries.
Keep all attempts and findings. Without both decisions pause here.
Escalate any further rework to the designated human.

After approval record the ticket-relative plan digest and authorization.
Before implementation a publication worker must use `gh` to synchronize
issue #42 with the stories and criteria including failure cases. Keep PR
#43 in draft. Preserve the revision 2 publication binding in history.

## Rename after the domain move

In a new commit change `tickets/workflow/042-m3-2-75-ticket-domains`
to `tickets/workflow/042-ticket-domains`. Keep the branch, stable ID
`draft-m3-2-75-ticket-domains`, draftId, issue number and approved plan
reference. Only the live slug and directory fields change for the rename.

Keep `tickets/moves.json` and the attempt 3 ledger as historical records
of the 21-root cutover at `e6ba1dae6edcca4cbee669ecaf2dd9e31bc46b8a`.
The map requires equal basenames and #42 has no mapped pins. Document
the next path in the workflow guide and update current links. Add no
alias, map chain, parser change or general rename support.

TASK-001 through TASK-005 describe the original work. Verify that cutover
against its own source and destination commits. Apply TASK-006 separately
and reconcile the final tree with both moves. Retain V-001 through V-011
coverage, rerun affected checks and all locked checks, and document the
basis for every unchanged result. Recheck main and inventory before merge.
Stop on drift and renew affected evidence and decisions.

Focus attempt 4 on the delta while requiring fresh independent assessment
of every criterion on the new candidate and both specialist approvals.
Keep the full classification and post-merge checks below.

## Publication and ownership

Future drafts stay at `tickets/draft-<slug>/` until assigned a number,
then publish directly at
`tickets/<primary-domain>/<padded-number>-<stable-slug>/`. Keep
`issue.directory` as the basename. Title and label changes never move it.

Choose the area responsible for the outcome. For example, this ticket changes
how contributors organize work, so use workflow and label engine as secondary.
Use labels for work type too. Reconcile this proposal at cutover.

| Primary domain | Responsibility | Issues |
| --- | --- | --- |
| workflow | Process, policy, contracts and roadmap | 001, 009, 010, 017, 019, 021, 023, 025, 029, 040, 042, 044 |
| engine | CLI, readiness, validation and runtime distribution | 003, 005, 007, 027, 031, 038 |
| tooling | CI, lint and development checks | 013, 034, 035 |

## Offline interface

Run `workflow find 38` at the repository root. After migration it prints
`tickets/engine/038-m3-2-5b-ticket-validation` and a newline. Use the working
directory directly. No ancestor search, Git, network, index, schema loading
or readiness calculation is needed. Existing commands still take paths.

- Parse one positive ASCII decimal argument. Strip leading zeros then pad to
  at least three digits. Match that exact prefix and a hyphen followed by
  lowercase ASCII alphanumeric segments separated by single hyphens.
- Scan real directories directly under `tickets/` and one level below
  letter-led lowercase domain slugs. Reserve `draft-` and exclude numbered
  roots from descent. Keep the three project names in project guidance.
  Reject a linked tickets root and skip symlink entries. A failed scan takes
  precedence over any result. Report every collision in lexical path order
  before reading metadata.
- For one candidate allow missing `ticket.json`. Read present files with
  strict JSON parsing. Check legacy numeric IDs and issue URL numbers where
  present. For v1 require published status and matching issue number,
  directory and slug. A draft-prefixed stable ID is valid. Reject unknown
  explicit versions and malformed binding fields. Keep full validation
  separate. Return 0 on success, 2 for usage and 1 for lookup errors.
  Errors identify the problem on stderr with empty stdout.

## Evidence and cutover

1. Capture literal validation and historical baselines. Once lookup and
   compatibility support pass fixture tests, freeze a clean source commit
   containing this published ticket. Retain that commit for the original
   tree permalink. Record all source paths, modes, SHA-256 values, bindings,
   decision inputs and frozen records. Inspect local and ignored files too.
   Stop on incomplete scans, edits, unexpected contents or collisions.
2. Propose a strict repository file `tickets/moves.json` containing
   `version` (1), `sourceCommit` (full pre-move Git ID) and `moves` (array).
   Each row has `from` and `to` as exact repository-relative flat and grouped
   directories with identical basename, plus `pins` as an array of approved
   file suffix and digest pairs using fields `path` and `sha256`. Default to
   an empty array. Include #38's `review/attempt/1/human-overview.md` with
   digest `14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb`.
   Include #40's `review/attempt/3/human-overview.md` with digest
   `2d53721797738bf7abacf586ef78d9549afb8ee35b53fd5ba2b913017011a500`.
   Reconcile every additional approved flat pin before review.
   Account for already grouped roots separately. Reject unknown fields,
   duplicate keys, repeated numbers, paths or destinations, invalid digests,
   noncanonical paths, absolute paths, traversal and aliases.
3. Try the literal repository path first. Only genuine absence under a
   canonical legacy root with a reference SHA-256 and no reference commit
   permits map lookup at the Git root. An enclosing sourceCommit has no
   effect. Require one exact source, suffix and digest entry. Preserve the
   suffix under the mapped directory and compare the regular file against
   the original citation's digest. Use contained no-follow operations on
   every component for legacy reads, map and target. Never search by hash,
   chain maps or rescue read errors. Keep the original diagnostic path and
   pointer. Ticket-local pins, retained revisions and Git reads are unchanged.
4. Review the proposed ledger and map before moving. Move each flat root
   intact. Commit map, moves, live link repairs and guidance together.
   Audit README, AGENTS, docs, skills, workflow guides, examples, tests and
   ticket links in both directions. Preserve quotes, historical commands
   and frozen files. In the workflow guide link the new map and original
   tree after #17's directory and attempt maps. Give each affected frozen
   link a live companion and a commit permalink, including the approved
   brief's link to `docs/workflow.md#find-files-from-before-the-directory-move`.
   Replay `tickets/005/implement/attempt-2.json` at
   `18b357bfaae07b7376e1d00ce89dcf6214721e91`.
5. For rollback restore literal paths, prior map state and live references
   together before retiring support. If newer files or pins depend on grouped
   paths, stop for a reviewed inverse migration preserving later decisions,
   attempts and additions.

## User stories

**US-001** As a contributor, I want to browse all published tickets by primary
domain, including legacy tickets so that I can find earlier work in my area
without knowing issue numbers.

**US-002** As a ticket author, I want to choose one stable home for a draft at
publication and use labels for work type and secondary domains so that I can
update the title or labels as the work evolves without moving the ticket.

**US-003** As a reviewer, I want to find a ticket’s repository-relative path
offline by issue number alone so that I can use existing commands on flat or
grouped tickets even when they lack metadata.

**US-004** As a reviewer, I want to know why a lookup cannot identify a single
ticket reliably so that I can investigate missing, conflicting or inaccessible
records before reviewing the wrong work.

**US-005** As a contributor, I want to follow current links into and out of
moved tickets and trace old paths to their new locations so that I can resume
work from either current documentation or a historical handoff.

**US-006** As an approval reviewer, I want to verify the exact evidence cited by
earlier decisions after tickets move so that I can distinguish a relocation from
a change to the approved material while preserving the original decision and its
references.

## Acceptance criteria

**AC-001** (US-001, US-002) The publication guide keeps unnumbered drafts
directly under tickets/ and shows how to choose one primary domain from
workflow, engine and tooling for cross-domain work. At publication the ticket
lives at tickets/<primary-domain>/<padded-number>-<stable-slug>/. Work type and
secondary domains use labels. Editing the title or labels leaves the path and
ticket ID unchanged.

**AC-002** (US-001, US-003) At cutover, every published issue in the current
inventory has exactly one grouped directory and lookup returns that directory.
Include metadata-free and pre-v1 tickets, already grouped tickets and the
published migration ticket. No flat aliases or duplicate roots remain.
Unnumbered drafts stay in place.

**AC-003** (US-003) Given one matching directory in either layout, the installed
standalone CLI lookup works offline with the issue number alone and prints only
its repository-relative directory on success. It works with absent metadata,
legacy metadata and a published v1 ticket whose stable ID still starts with
draft-.

**AC-004** (US-003, US-004) Queries for 7 and 007 find 007-example and never
070-example or 700-example. Issue 1000 finds 1000-example. Only a whole,
correctly padded issue number and valid slug at the flat or grouped level
qualify. Files, symlinks, drafts and nested decoys under tickets or attempts
cannot supply a match.

**AC-005** (US-004) Missing input, zero, negative numbers and non-decimal text
produce a usage error. A complete search with no match identifies the missing
issue. Every lookup failure exits unsuccessfully, sends the diagnostic to stderr
and leaves stdout empty.

**AC-006** (US-004) When multiple directories share a number, the diagnostic
lists every candidate path in a stable order, including different slugs in one
domain, matches across domains and flat versus grouped collisions. Metadata
cannot break a tie.

**AC-007** (US-004) An unavailable tickets root or unreadable search location
identifies the affected path and prevents a success or no-match result, even if
another directory yielded a candidate. For a sole match, unreadable, linked or
malformed metadata and contradictory issue bindings produce distinct actionable
errors. Examples include a conflicting legacy issue URL or a v1 number,
directory, slug or publication state inconsistent with the directory.

**AC-008** (US-003, US-004) Existing path-based callers still work without a
lookup. For equivalent flat and grouped inputs, validate accepts a valid v1
directory and still rejects an incorrect issue basename. Legacy lookup does not
opt a ticket into v1. The same explicit workflow and state inputs yield the same
next, status and graph results as before.

**AC-009** (US-001, US-005, US-006) The reviewed move map pairs each moved flat
directory with one unique grouped destination and links readers to the pre-move
tree. Comparing both inventories accounts for each moved file once with its
basename, internal layout and mode intact. New files and deliberate live edits
are identified separately. Missing files, collisions, overwritten local work or
unexplained changes fail the migration check.

**AC-010** (US-005) Current links and anchors resolve to the intended targets
from outside tickets, between tickets and from moved tickets back to repository
documents. The audit flags broken live links. For links in frozen records
affected by the extra parent level, readers get a current link and an original
commit view without edits to the record. This includes the approved research
brief’s workflow link.

**AC-011** (US-005, US-006) Readers can follow the earlier directory and attempt
maps and then the new map from tickets/005/implement/attempt-2.json to its
current file. The original path at commit
18b357bfaae07b7376e1d00ce89dcf6214721e91 still yields the same Git blob.
Historical commands and quoted paths remain intact.
Before merge, the full `sourceCommit` in the reviewed `tickets/moves.json`
identifies the exact pre-move commit and is an ancestor of the reviewed head.
Every approved flat path at that commit matches its original SHA-256. A
missing commit, failed ancestry check, missing file or digest mismatch blocks
merge.

**AC-012** (US-006) Before and after relocation, frozen records have identical
byte digests, including earlier decisions, their references and approved inputs.
Ticket #38 and the published migration ticket pass offline validation with the
required Git history. The original #38 merge approval still verifies its flat
repository path for human-overview.md against the original SHA-256 despite the
enclosing sourceCommit.

**AC-013** (US-006) A repository SHA-256 reference without its own commit reads
the literal working-tree file first, even without a map. Only a genuinely
missing legacy path may resolve through the reviewed map to one in-repository
regular file with the original digest. A wrong digest at the original path,
unreadable file, directory or broken link fails even with a correct mapped copy.

**AC-014** (US-006) For a missing legacy pin, an absent, invalid, ambiguous or
conflicting mapping, an escaping or symlinked destination, or a missing,
unreadable or modified target fails validation at the original citation.
Matching bytes elsewhere cannot rescue it. Ticket-scoped working-tree pins and
references without a SHA-256 gain no relocation fallback.

**AC-015** (US-006) Commit pins resolve only in the named commit, before and
after grouping. Repository pins use the recorded path and ticket pins use the
unique valid ticket with the stable ID in that tree. Missing objects, missing
paths, ambiguous ticket IDs and digest mismatches still fail even when a mapped
working copy has matching bytes.

**AC-017** (US-003, US-005, US-006) After cutover, only #42 changes basename.
Both workflow find 42 and workflow find 042 return only
tickets/workflow/042-ticket-domains with a newline. The published slug is
ticket-domains and issue.directory is 042-ticket-domains. The original
identity, issue number, draftId, approved plan binding and earlier decisions
remain verifiable. Readers can trace the flat and first grouped paths to the
current ticket. A second root, stale live link, broken pin, changed snapshot
or inconsistent binding blocks handoff.

## Implementation and verification

### TASK-001 · V-001

Document the publication transition in AGENTS.md and the workflow and contract
guides. Keep this issue flat until cutover. Assign every numbered root one home
using the proposed inventory. Capture baseline command results and evidence
before changing behavior.

**V-001** (AC-001, AC-002) Walk a cross-domain draft through publication and
title and label changes in a fixture. Check the draft stays flat until numbered,
only the primary domain determines its parent and ID, slug and issue basename
remain stable. Reconcile the proposed assignments with all actual roots.

### TASK-002 · V-002, V-003, V-004

Add find in cli.py. Pass the root and contained filesystem operations by keyword
to software-development workflow code for matching, ordering and binding checks.
Keep no-follow operations in files.py and leave existing callers independent.

**V-002** (AC-003, AC-004) In tests/test_cli.py exercise flat and grouped
directories with absent, legacy and published draft-ID metadata. Assert exact
stdout and exit 0. Distinguish 7 and 007 from 070 and 700, accept 1000 and skip
invalid padding, malformed slugs, files, links, drafts, nested tickets and
attempts.

**V-003** (AC-005, AC-006, AC-007) Check empty stdout and actionable stderr.
Expect exit 2 for omitted, zero, signed, non-ASCII or nondecimal input. Expect 1
for no match, all sorted same-domain, cross-domain and mixed-layout collisions,
missing root and injected enumeration errors even after a hit. Distinguish
unreadable, linked and malformed metadata from conflicts in legacy ID or URL and
v1 publication, number, basename or slug.

**V-004** (AC-008) Compare next, status and graph to the captured baseline on
identical explicit inputs. Run validate directly on flat and grouped v1 fixtures
and reject wrong basenames in both. Confirm a legacy lookup leaves files and
validation eligibility unchanged.

### TASK-003 · V-005, V-006

Implement exact move-map interpretation in the workflow package. In
ticket_context.py restrict fallback to the eligible repository working-tree
read. Preserve the original citation and digest comparison. Keep local_git.py
and ticket_git.py history semantics intact.

**V-005** (AC-013, AC-014) Exercise files and validation tests with literal
success without a map, genuine absence with one authorized target and matching
bytes elsewhere. Require failure at the original path and pointer for changed,
unreadable, linked, broken or non-file originals, missing or malformed maps,
duplicate keys, conflicting rows, traversal, aliases, unlisted pins, wrong
digests and missing, linked, unreadable or modified targets. Prove ticket and
digest-free reads cannot relocate.

**V-006** (AC-015) In the validation matrix create pre- and post-move commits.
Verify literal repository paths and unique valid stable-ID ticket roots within
each tree. Fail missing objects or paths, duplicate valid IDs and digest
mismatches even with a matching working copy.

### TASK-004 · V-007, V-008

After compatibility tests pass, freeze the clean pre-move commit. Generate and
inspect the map and file ledger before moving any directory. Move once, preserve
modes and evidence and update live references in the same cutover commit.

**V-007** (AC-002, AC-009, AC-012) Compare Git and disk inventories in both
directions by mapped path, mode and SHA-256. Check every number with find,
including already grouped roots and this issue. Require no aliases, unchanged
drafts and frozen bytes, enumerated additions and explained live edits. Trial
deletions, collisions, local edits, extra files and mode drift must block
cutover. Record the full pre-move commit ID in the ledger.

**V-008** (AC-010, AC-011) Resolve live inbound, cross-ticket and outbound links
and anchors before and after. Inject a broken link to verify detection. Inspect
companion links and original views for each frozen exception including
plan/research.md. Follow both #17 maps and the new map to
tickets/engine/005-workflow-readiness/implement/attempt/2/summary.json. Compare
the original #005 blob ID at the documented commit across runs.
Compare `sourceCommit` in `tickets/moves.json` with the full pre-move ID from
V-007. Set `source` to that ID. At the reviewed head, require
`git merge-base --is-ancestor "$source" HEAD` to exit 0. Read each approved
flat path from the pre-move commit and compare its SHA-256 with the approval,
including #38 and #40. Record the IDs, ancestry result and digests for
migration-integrity review.

### TASK-005 · V-009, V-010, V-011

Verify the candidate in a clean checkout with history, rehearse reversal in
isolation and preserve results, deviations and self-review in the implementation
attempt. Block handoff on any failed required check.

**V-009** (AC-012, AC-013, AC-015) Run workflow validate offline on #38, #40 and this
published ticket before and after the move. Confirm each unchanged #38 and #40 merge
input resolves from its flat citation to the mapped overview with the original
SHA-256 despite sourceCommit. Corrupt the target in a fixture and require
failure.

**V-010** (AC-002, AC-003, AC-008, AC-012) Run the six locked checks in order
and require green CI for the reviewed source. Install the fresh wheel in
isolation. Outside the source tree, test offline find on both layouts and
validate a grouped v1 fixture with the map and local history.

**V-011** (AC-002, AC-009, AC-010, AC-011, AC-012) Revert the cutover in a
disposable checkout with compatibility code present. Repeat inventories, link
audit, historical replay, all number lookups and all validations against the
baseline. Check literal pins before withdrawing support.

### TASK-006 · V-013

In one new commit move the entire grouped #42 directory, update its current
slug and issue.directory, repair live links and add the explicit #42 path
after the domain map in docs/workflow.md. Preserve the published branch
history, map, ledger and frozen files. Stop on local conflicts or destination
collisions.

**V-013** (AC-017) Inventory both sides by path, mode and digest including
ignored files. Explain every live edit and addition. Validate #38, #40 and #42
offline and check all 21 lookups. Compare the three previous decisions and
every input digest against the retained revisions. Exercise v1 stable-ID and
literal Git references at the old and new commits. Test duplicate roots,
mismatched metadata and a broken link in isolation. Follow both old paths,
audit anchors and rehearse reversing the rename with its metadata and links
before replaying the original rollback.

### Locked checks

Run V-010 from a clean build tree. Prime the isolated wheel builder before
pytest runs its offline wheel test.

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

## Verify the published history after merge

After human merge approval, the publication worker must merge PR #43 into
`main` with a **merge commit**. Keep completion pending even if GitHub
closes #42 automatically.

1. Make a fresh full clone of the canonical repository. Confirm the merge
   commit is on `origin/main`. Read `sourceCommit` from `tickets/moves.json`
   at that merge commit and require the exact full ID recorded in V-008.
2. Set `source` to that ID. Require
   `git merge-base --is-ancestor "$source" origin/main` to exit 0.
3. Require `git show "$source:$path"` to succeed for each approved original
   flat repository path. Compare the extracted bytes against the original
   approved SHA-256 for each pin, including #38's
   `tickets/038-m3-2-5b-ticket-validation/review/attempt/1/human-overview.md`
   (`14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb`),
   #40's
   `tickets/040-review-overview-skill/review/attempt/3/human-overview.md`
   (`2d53721797738bf7abacf586ef78d9549afb8ee35b53fd5ba2b913017011a500`)
   and every further approved flat pin identified at cutover.
4. Record the remote, merge commit, main tip, source ID, ancestry result
   and per-path digests in the ticket. If evidence is missing or a check
   fails, keep completion pending, escalate to the maintainer and repeat
   the check in a fresh clone after repair.

## Risk and decisions

The owner is the only user of this pre-release project.
The [Elevated assessment](plan/risk-assessment.json) applies because changing
publication and paths can break scripts and bookmarks, and fallback could
conceal changed evidence. A bounded map and rehearsed reversal keep the
operation reversible. No change to v1, approval authority, automated
publication or archiving is planned. Stop for replanning and renewed
decisions on material changes. Severe or irreversible impact requires
Critical handling, explicit prior human approval and independent verification.

After self-review, freeze one brief with the reviewed source, revision,
criteria, implementation handoff and checks. Dispatch three fresh reviewers
independently across every criterion. Keep reports private until final.
Use the same provider for them and two separate specialists covering
migration-integrity (inventory, links, retention and rollback) and security (containment,
untrusted metadata and pin resolution). Require all five current approvals
and separate synthesis. Preserve originals and dissent. Missing evidence,
open defects or failed checks block progress.

After fixes, require fresh independent classification of the full base-to-head
diff against trusted policy, approved risk, findings and current evidence.
Follow verified worker assignments and repeat uncertain low-effort assessment
with a fresh medium-effort classifier. Keep gaps pending. Preserve attempts,
record rerun reasons and renew stale checks and approvals. Escalate unresolved
review rework or reclassification at three attempts.

A separate worker prepares the human review from verified synthesis. Link it
from the PR targeting main with `Closes #42`, checks, gaps and
disagreements. Require current CI and a separate human merge decision before
using a merge commit. Research approval carries forward. The next decision is
product owner approval of this exact plan.

[Structured tasks and checks](plan/technical-plan.json) ·
[Planning handoff](plan/planning-handoff.md)

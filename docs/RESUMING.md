# Adopt a resumable work record

Workflow Kit's AGENTS.md works on its own. Adopt this optional guide if your
team needs to resume work from a fresh clone without access to earlier chats.
Plain tracked Markdown and your established workflow are sufficient.

## Adopt

1. Use your existing tracked work record if you have one. Otherwise agree
   with your team on a tracked location, such as a section of a work log or
   a file per change. Keep the project's existing naming and archive rules.
2. Copy this guide from your verified Workflow Kit source, manually or
   using the installer's `--resume-guide` option. Merge existing files by
   hand. Record the kit revision and local adaptations.
3. Add a short instruction to your project's AGENTS.md identifying the
   record location and how to find the entry and branch. For example:

   > Start or resume changes using the matching entry in WORK.md on the
   > change branch. Update and commit the entry at each handoff, following
   > docs/RESUMING.md. Use the issue number or agreed local change ID.

   Substitute an existing location if available. Keep unfinished records
   accessible on a shared branch that a fresh authorized clone can obtain.
   Follow the existing review and publication process for record updates.

Use separate fresh workers per assigned step according to AGENTS.md. The
dispatch, handoff and review templates are optional; equivalent instructions
and reports work too. The optional Codex adapter provides example planner,
implementer and reviewer roles. The optional `verify-acceptance` skill assesses
US/AC/INV evidence without requiring those roles. Obtain them from the same
verified kit source and follow the adapter or skill installation instructions
for your host. No host, skill, new runtime or prescribed record layout is
required.

## Maintain the record

Update the tracked record at each handoff, including blocked and unsuccessful
attempts. Keep prior attempts and the latest status identifiable. Use concise
summaries or tracked supporting files containing enough relevant evidence
for recovery. Links to external sources and native records establish
provenance but also summarize the facts, outcomes and decisions needed offline.
Exclude private chat/session logs, credentials and sensitive diagnostic output.

Here is a fictional example of an entry. The attempt labels,
names, command output and SHA placeholders illustrate the format;
substitute actual evidence in your project. Use the agreed wording and IDs
for requirements and record any approved changes to them.

```markdown
# Change 12 — Document CLI help

- Branch: 12-document-cli-help; native issue #12, PR #15 (if GitHub).
- Agreed plan: add a help example, run CLI tests and review independently.
  Scope: documentation only. Rollback: revert the documentation change.
- US-1: A new user can discover the help command.
- AC-1 (US-1): README shows a working example; help exits zero.
- AC-2 (US-1): An unknown option still exits nonzero.
- INV-1: No CLI behavior changes.
- Risk: lightweight, reversible wording; retain agreed independent review.
- Research: official project CLI reference at docs/cli.md (baseline SHA below).
  Help syntax documented there. Existing command preferred over a new wrapper.
  External reference if relevant: source, applicable version, finding,
  rationale, alternatives and limitations. No unresolved research gaps.
- Baseline: <full baseline commit SHA>; agreed issue plan snapshot.

## Attempt 1 — implementation and self-review
- Assignment: worker W1, implementation, README only; input plan above.
- Requested provider/model/effort: Provider A / Model A / medium.
  Verified actual: Provider A / Model A, confirmed by host execution metadata;
  effort unknown (host hides it). Settings requirement pending if required.
- Assessed SHA: <full R1 commit SHA>.
- AC-1: pass, CLI help exited 0 and documented syntax matched output.
- AC-2: unverified, unknown-option check was never run.
- INV-1: pass, R1 diff contains only README edit.
- Finding: missing failure-case evidence; blocking. Assigned separate check.

## Attempt 2 — verification
- Assignment: fresh worker W2, verification; R1, plan and attempt 1 evidence.
- Requested: Provider A / Model B / low; actual same, confirmed by host
  execution metadata.
- Assessed SHA: <full R1 commit SHA>.
- Check: `app --unknown-option` exited 2, printed usage and made no writes.
  AC-2 pass; prior missing-evidence finding resolved.
- Checks: project documentation and CLI test suite passed, 8 tests at R1.
- Decision: plan scope confirmed by maintainer Alex in issue #12 at
  <date>; scope is documentation only. Publication and merge approvals
  pending. Independent review pending.

## Current handoff
- Assessed SHA: <full R1 commit SHA>.
- Record location: WORK.md, change 12. Record update committed separately.
- Current gate: independent review pending; settings gap for attempt 1
  requires reconciliation if project requires verified effort.
- Next action: orchestrator confirms revision/evidence, delegates a fresh
  independent reviewer, then seeks any outstanding human decisions.
```

For every assignment retain the worker identity, role, inputs, scope,
completion criteria, requested settings and actual verified settings with
provenance. Record unknowns explicitly. For each assessed revision include
actual checks, outcomes, findings (blocking/advisory), dispositions, review
verdicts, risk reassessment, human decisions with approver, scope, revision
and evidence, outstanding gaps and the next action. A completed step or
passing assessment does not supply human approval.

## Resume from a clone

1. Read AGENTS.md and the record on the intended change branch. Recover the
   agreed plan, baseline, requirements, scope, attempts, decisions and next
   pending step. Missing or inaccessible required baseline evidence leaves
   the relevant gate pending; restore it from authorized records or
   reconcile with the designated human before proceeding.
2. Establish the current commit, working-tree state, assessed SHA and commit
   containing the record update. With Git, use `git rev-parse HEAD`,
   `git status --short` and `git log -1 -- <record-path>`. A record
   typically documents an earlier assessed SHA because the evidence update
   itself creates a later commit. Preserve that assessed SHA.
3. Inspect changes since the assessed SHA with
   `git diff <assessed-SHA> HEAD` and inspect staged, unstaged and
   untracked changes. Review the base and intervening commits too. If
   the assessment includes uncommitted changes, identify them precisely in
   the record or commit and reassess them before relying on the evidence.
   For an evidence-only commit, explain the diff and which results still
   apply. For affected requirements, checks or findings, obtain fresh
   verification and review. Unknown ancestry, missing objects or unclear
   applicability leave evidence unverified. Renew required approvals for
   the current revision, even when only record files have changed.
4. Resume the first eligible unfinished step using a fresh assigned worker.
   Retain any previous evidence and assignments, including failed attempts.

## Preserve native decisions

For GitHub projects, the issue and PR remain authoritative. Keep the agreed
plan in the issue. Obtain explicit human publication approval for every agreed
plan change, including minor edits. Publish and confirm the update there before
proceeding. Cross-link the issue and PR, and keep native reviews and approvals
in the PR. The tracked record adds recovery context and dated snapshots. Check
relevant live issue and PR state, current head and base, required checks,
reviews and applicable rules before relying on them. If native and tracked
records disagree, pause the affected step, reconcile with the authoritative
record and designated people, then record the resolution. An old approval
cannot authorize a new revision.

Before merge, check the current default branch, intended closing issue set
and GitHub-recognized closing links, including an empty set for references
only. After merge, verify that intended issues actually closed. When offline,
recover the work locally and leave any gate requiring unavailable live
evidence pending. Without GitHub, use the established work record and
approval process instead. Record discrepancies and missing evidence in
either case.

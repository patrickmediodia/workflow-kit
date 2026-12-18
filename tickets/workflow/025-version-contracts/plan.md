# Version the contracts for structured tickets

**Approved plan.** Revision 1 of `draft-version-contracts`, the first M3
ticket. The product owner approved this revision for publication and
implementation. [GitHub issue #25](https://github.com/patrickmediodia/workflow-kit/issues/25).

## Scope

Give authors and tools a common offline format for new tickets that opt in.
Define the files needed at each stage and supply examples that show which
facts a reviewer can rely on. Leave historical tickets and readiness behavior
unchanged. Later tickets cover runtime validation, ticket and review rendering,
and freshness checks. This work keeps the current review writer and does
not automate workflow execution or approvals.

## User stories

- **US-001** As a ticket author, I want to identify the artifact format and
  required inputs for my current stage so that I can prepare a complete
  handoff offline without inventing later results.
- **US-002** As a product owner, I want to follow the exact draft revision I
  approved into its published issue so that I can verify what I authorized
  even after the ticket changes.
- **US-003** As an implementer, I want to trace each story through its
  acceptance criteria to tasks and planned checks so that I can distinguish
  work still to verify from work backed by evidence.
- **US-004** As a reviewer, I want to identify the revision and attempt each
  finding and check covers so that I can tell which evidence applies after
  a change.
- **US-005** As a merge approver, I want to distinguish the original review
  conclusions from subsequent classification, publication results and human
  decisions so that I can reconstruct what was known at each decision.
- **US-006** As a CLI user, I want to keep checking readiness from explicit
  completion records so that I can continue existing work without migrating
  my tickets or rewriting historical records.

## Acceptance criteria

Each fixture states its expected result and, for failures, the offending
field or relationship. Check structural cases offline against the schemas.
For cross-file and historical rules, document the expected semantic result
for later validation. This ticket adds no runtime validator or renderer.

- [ ] **AC-001 (US-001)** The opt-in contract lists each artifact’s path,
  schema and required stage inputs, including conditional and later inputs.
  All Draft 2020-12 schemas pass meta-validation and resolve references
  locally without network access. A valid example uses different schema and
  workflow versions. Missing or unsupported schema versions fail the pinned
  contract even with a valid workflow version.
- [ ] **AC-002 (US-001, US-003)** A complete planning example passes without
  implementation or review results. Each contracted artifact has a valid
  example and a failing case missing a required field. The stage guide
  identifies the gap when a required artifact is absent.
- [ ] **AC-003 (US-002)** Paired examples show an unpublished draft without
  an issue number and a published ticket linking the same draft ID and
  approved revision to the GitHub-assigned issue and stable padded directory.
  A title change preserves identity. A missing issue binding or substitution
  of an unapproved revision is marked invalid.
- [ ] **AC-004 (US-003)** The contract specifies ID formats, uniqueness
  scopes and reference targets. A linked plan traces every story to criteria
  and each criterion to tasks and planned checks. Completed evidence links
  back to the checks. Examples flag duplicate IDs, dangling references,
  uncovered criteria and a planned check claimed as completed without evidence.
- [ ] **AC-005 (US-004)** Findings and check results identify the ticket,
  stage, attempt, plan revision and reviewed inputs. Examples preserve
  attempt 1 across a plan edit and retain it when attempt 2 starts. They
  flag attempt 0 and evidence attributed to a different ticket, attempt or
  reviewed revision.
- [ ] **AC-006 (US-004, US-005)** A frozen synthesis records criterion
  outcomes (pass, fail or unverified), evidence or gaps, dissent and
  resolutions. Adding classification and publication results leaves the
  synthesis byte-identical. A pending check remains a gap in the original
  record even when a later record reports success.
- [ ] **AC-007 (US-002, US-005)** The ordered human decision history in
  `ticket.json` identifies the person, gate, decision, time and applicable
  revision. A later decision preserves earlier entries. Examples distinguish
  an explicit merge approval from a favorable recommendation, classification
  or publication result alone, which leaves approval pending.
- [ ] **AC-008 (US-006)** Historical tickets remain byte-identical. With
  `examples/workflow.yaml` and `examples/ticket.json`, the existing CLI
  `status` and `next --json` retain baseline output and exit successfully.
  Only `user-stories` and `technical-exploration` are ready. Both commands
  exit nonzero on separate copies omitting `completedSteps` or listing only
  `research-approval` without its prerequisite `research`.

## Implementation tasks and planned checks

1. **T-01 · Schema set and stage guide (AC-001, AC-002).** Put versioned
   schemas in `workflows/software-development/schemas/v1/`. Map paths,
   order, cardinality and route conditions from planning through review
   and publication. Use the six planning roles from ticket 001. Keep
   `schemaVersion` independent of `workflowVersion`. **Check V-01** with
   a development-only offline test harness. Meta-validate schemas, resolve
   every reference locally and compare structural fixtures to expected
   outcomes, including missing fields, bad versions and invalid verdicts.
2. **T-02 · Identity and decisions (AC-003, AC-007).** Define draft ID,
   approved revision, repository and issue binding, stable slug and ordered
   decisions in `ticket.json`. **Check V-02** by comparing draft, publication,
   rename and later decisions. Inspect mismatched revisions and examples
   where no human granted approval.
3. **T-03 · Traceability (AC-002, AC-004).** Define ordered IDs and links for
   stories, criteria, tasks, planned checks and results. **Check V-03** by
   tracing a planning-only fixture, then a completed one. Inspect expected
   failures for duplicate, broken, uncovered and unsupported claims.
4. **T-04 · Review evidence (AC-005, AC-006, AC-007).** Model implementation
   summaries, self-review, independent and council routes, specialist reports
   and frozen synthesis. Include recommendations, decision needs, risks,
   awareness and reviewed diagram inputs. Bind evidence under
   `<stage>/attempt/<N>/` to the reviewed inputs. Store later classification
   (including base, head, route, gaps and metrics), CI and publication
   separately. **Check V-04** on both routes. Inspect attempt and revision
   mismatches, compare synthesis bytes before and after later events and
   confirm pending checks and decisions remain visible.
5. **T-05 · Compatibility (AC-008).** Capture base CLI results before the
   change. **Check V-05** by comparing outputs and exit codes for the
   example and both invalid copies, then compare every historical ticket
   with the base. Keep test fixtures outside the historical ticket tree.

## Risk and approval gates

**Standard.** New opt-in schemas, examples and test tooling define a shared
interface for authors, reviewers, approvers and future validators and renderers.
Ambiguous links could make stale evidence look current or a recommendation
look like human approval. The change is bounded and compatible. Existing
readiness behavior, historical records, review assignments and decision
authority stay intact. No migration is required. Before adoption, revert
the additions together. If consumers have adopted v1, preserve their records
and reassess compatibility before withdrawing support. Return material scope
changes to planning. Breaking, operational or authority changes require at
least Elevated review.

**Verification.** Check schema validity, local reference closure and structural
fixtures offline (AC-001–002). Inspect semantic examples against expected
failures, compare frozen bytes and verify explicit decisions for both simple
and council routes (AC-003–007). Compare historical files and readiness
success and failure cases with the base (AC-008). Require all four locked
checks locally and in CI, covering Ruff format, Ruff lint, mypy and pytest.

**Gates.** Research direction is accepted. Obtain product owner approval of
the rendered plan before issue publication. Publish before implementing on
an issue branch from main. Require implementer self-review and one fresh
independent reviewer’s approval. Verify each worker’s assigned settings.
After fixes, a fresh independent classifier compares the full final diff and
both revisions against trusted base policy, approved risk, criteria, findings
and remediation. Record uncertainty and retry with a fresh medium worker
after an uncertain low-effort assessment. Apply stronger requirements,
refresh affected evidence and approvals, and escalate missed human gates.
Preserve attempts and metrics under the workflow retry rules. Keep the
existing brief writer where required. Missing coverage, uncertainty, open
blockers or pending checks prevent merge. Present current evidence and
classification for separate human approval before merging the linked PR.

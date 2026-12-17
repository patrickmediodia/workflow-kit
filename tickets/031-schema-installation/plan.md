# M3-2.5a · Install and verify the complete v1 schema set

**Workflow Kit · Revision 1 · Elevated · Awaiting product owner approval**

This plan proposes one distribution with two mapped Python packages and a complete
offline schema check on first v1 use. A damaged installation can currently
blame a ticket, crash or accept a draft despite a missing schema. This change
gives maintainers one source per schema and tells reviewers when to repair
the installation. See the [#29 research brief](https://github.com/patrickmediodia/workflow-kit/blob/942c75b55b11f139c25c66ace1f9fe2ae4e84d52/tickets/029-m325-research/research.md).

Keep #25 contracts, examples, links and historical evidence intact. M3-2.5b
will start from merged A under separate approval and move ticket rules and
shared file and Git operations. Defer plugins, discovery by issue number,
domain grouping, history migration, rendering, freshness checks and releases.

## User stories

- **US-001** As a ticket author, I want the same offline validation from a
  checkout without symlink support and from installed releases so that I can
  share a ticket without changing its contents or setup instructions.
- **US-002** As a workflow maintainer, I want edits to the documented schema
  sources to reach editable installs and future releases so that I can maintain
  one authoritative copy of each contract.
- **US-003** As a reviewer, I want validation to identify an incomplete or
  invalid schema installation even when my draft uses only part of it so that
  I can fix the installation before trusting a result or requesting ticket edits.
- **US-004** As an engine maintainer, I want to validate a local schema set
  independently of software development records so that I can reuse offline
  reference resolution and diagnostics across workflows.

Each outcome has an independent test below. The fixed inventory and existing
#27 scenarios bound the effort. Internal interfaces can evolve within these
constraints. Ship the loader and packaging together.

## Acceptance criteria

- [ ] **AC-001 (US-001, US-002)** A fresh checkout with symlinks disabled
  supports editable installation, direct wheel creation and rebuilding a
  wheel solely from the unpacked source distribution. Each artifact carries
  all 17 #25 schemas exactly once with unchanged names, bytes, IDs and 80
  relative references. No tracked schema links or mirrored sources remain.
- [ ] **AC-002 (US-002)** Editing the canonical ticket schema changes the
  next editable process without reinstalling. Previously built wheels keep
  their original behavior outside the checkout with no source fallback.
  Restoring the edit restores editable behavior.
- [ ] **AC-003 (US-004)** A tiny unrelated set works without ticket imports.
  Resolve local Draft 2020-12 references and fragments, including unused
  definitions. Reject missing or non-schema targets without fetching.
  Enforce required URI and date-time checks. Preserve strict number handling
  and escaped JSON Pointers.
- [ ] **AC-004 (US-001, US-003)** Both Python entry points check the entire
  v1 set before reading ticket data. Reject missing, extra, duplicate or
  unreadable schemas, invalid UTF-8, malformed JSON, duplicate keys,
  nonfinite numbers, wrong dialect, invalid schemas, missing, repeated or
  unexpected IDs, broken references and unavailable required formats.
  A missing synthesis schema fails even for a draft. Repeated failures name
  the resource and reason in sorted relative path and pointer order, without
  a traceback, machine paths or misleading ticket errors.
- [ ] **AC-005 (US-001, US-003)** Healthy installs preserve #27 results for
  live and historical records. Planning permits an absent unpinned plan.md.
  Full validation requires it and checks supplied attempts. Keep schemaVersion
  independent of workflowVersion. The read-only CLI succeeds silently with
  exit 0, reports invalid tickets or installations on stderr with exit 1 and
  returns 2 for usage errors. Even with broken schemas, status, next, graph
  and readiness from explicit completedSteps remain unchanged.

## Tasks and required checks

Freeze the actual main revision, #25 inventory and #27 results first.
Agree on the registry interface before parallel package, registry and test
work in separate files. One integrator owns shared imports and entry points.

1. **TASK-001 · Packaging owner · AC-001, AC-002** Keep uv, the project
   identity, version, Python floor and CLI. In pyproject.toml select
   `setuptools.build_meta` and explicitly map `workflow_kit` to
   `src/workflow_kit` and `workflow_kit_software_development` to
   `workflows/software-development`. Add its package marker, disable
   implicit data and declare only `schemas/v1/*.schema.json` as workflow
   data. Remove all 17 src links. Ignore build and egg-info outputs.
   Pin a supported backend after clean Python 3.14 probes. Review uv.lock
   for unrelated changes. **V-001** Distribution verifier checks clean
   builds, archive counts and bytes against the independent baseline,
   installed import origins and the edit and restore experiment.
2. **TASK-002 · Registry owner · AC-003, AC-004** Put strict decoding,
   diagnostics, pointer escaping and `SchemaRegistry` in
   `workflow_kit.schema_registry`. Accept a resource directory, expected
   names, filenames, IDs and formats. Verify the complete set before use.
   Resolve schema positions against their applicable bases with local
   `referencing` resources and retrieval disabled. Return sorted diagnostics
   from `check(name, path, record)`. **V-002** Test owner replaces private
   validator patches with unrelated schemas, nested references, broken
   unused fragments, format and parsing faults and blocked network access.
3. **TASK-003 · Packaging owner and integrator · AC-004, AC-005**
   Packaging owns workflow `contracts.v1_registry()`, its fixed inventory
   including common and importlib.resources access. Cache only successful
   construction per process. Integration keeps `validate_planning(Path)`
   and `validate_ticket(Path)` in `workflow_kit.ticket_validation`,
   returning sorted, deduplicated diagnostics including registry errors.
   Load lazily. Route live context and historical Git checks through one
   temporary private ticket_schemas bridge until B. **V-003** Test owner
   injects each inventory fault in isolation, including an invalid ticket
   alongside a broken package. Compare both APIs, CLI and unrelated commands.
4. **TASK-004 · Integrator · AC-001–AC-005** Update README, design notes,
   local checks and CI together. Document build cache preparation and explicit
   future subpackage declarations. **V-004** Independent verifier runs
   locked Ruff format and lint, strict mypy and full pytest. Include src,
   tests, mapped workflow modules and any helper in type checks. Prove a
   deliberate workflow type error fails in a disposable copy. Prefer direct
   configuration. If the hyphenated directory prevents analysis, use a
   temporary Python-only copy under its import name for mypy. Keep all four
   check names and verify the ten-minute jobs on Ubuntu 26.04 with uv
   0.13.12 and Python 3.14 starting from a cold cache.

## V-005 · Final installed verification for all tasks and criteria

The independent verifier repeats V-001 through V-004 with the respective
owners after review fixes. Rebuild and reinstall from clean inputs. Record
revisions, commands, build requirements, results and untested platforms.
Allow downloads during setup to prime locked dependencies and isolated
builds. Run validation offline with socket and Git transport guards.

- Use a real checkout with `core.symlinks=false`. Test editable, direct
  wheel and source-distribution rebuilt wheel in separate environments.
  Remove access to original sources for the rebuild and wheel runs.
  Install wheels over locked runtime dependencies without re-resolution.
  Run each installed executable outside the checkout.
- Compare all nine staged overlays, 43 structural and 13 semantic faults
  with the baseline using real local Git pins. Check exact diagnostics,
  exits and unchanged input bytes. Cover containment, approval withdrawal,
  research reuse, all profiles, mixed providers and ambiguous history.
- Exercise publication, a plan edit and retry with retained history. Remove
  a retained input, verify the cited failure, restore it and confirm success.
  Repeat package damage and recovery, readiness and graph checks in each mode.

## Risk, rollback and decisions

**Elevated** applies because build and installation changes affect every
v1 consumer. A faulty inventory can block all validation. No ticket migration
or authority change is needed. Keep the last working artifacts. If B depends
on A, revert B first. Revert A's backend, mapping, loader and CI together
through review, resync and repeat installed smoke checks. Earlier symlink
and damaged-package limitations return.

1. Obtain product owner approval of these exact plan bytes. A publication
   worker uses gh to open an issue with stories and criteria before work.
   Branch from main and preserve the approved plan in a stable padded ticket
   directory. Record stage attempts from 1. Return material changes to planning.
2. Follow AGENTS.md and docs/workflow.md. The host coordinates separate
   workers and verifies dispatch settings. Preserve the implementation
   handoff and self-review. Freeze revision, plan, criteria, handoff and
   checks for three fresh independent council reviewers using one provider.
   Keep reports private until final. Require all three approvals, separate
   packaging and offline validation specialist approvals and independent
   synthesis resolving findings and dissent.
3. Refresh stale checks and approvals. Obtain fresh independent final
   classification against trusted base policy, both revisions, full diff,
   approved risk, criteria, findings and fixes. Complete stronger coverage.
   Preserve attempts, reasons, elapsed time, tokens and cost or unavailable.
   Escalate missed human gates and unresolved gaps. Stop automatic rework
   and reclassification at three council attempts and escalate.
4. A separate writer prepares review.md from verified synthesis using the
   review-artifact skill. Link the brief, checks, gaps and disagreements in
   the PR to main with `Closes #N` using the actual issue number. Require
   current CI and separate designated human merge approval.
5. Through the normal approval process, verify and link A's merged PR in
   docs/roadmap.md. Leave M3-2.5 open until B also merges, then link both
   PRs and mark completion.

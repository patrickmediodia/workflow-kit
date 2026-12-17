# Technical exploration for issue #34

Baseline 13d437420e981e6aefd4d11f3bdfc4ce4f48481b. Scope follows the owner's
research go-ahead reported by the host, [issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
and the research handoff. This is planning evidence only.

## Compatibility decision

The only targeted PLR0917 outside private helpers, local functions and tests
is TicketContext.check_pins(self, origin, pointer, value, revision=None).
The class is importable from workflow_kit.ticket_context and packaged. No
documented external caller or re-export was found in README, docs or the
package initializer. That cannot rule out positional consumers. Confirm
whether the owner treats this validation context as internal. If internal,
make revision keyword-only and update both recursive calls (list and mapping)
and ticket_approvals._replay. The three-argument call in record stays valid.
Check binding.planRevision precedence and revision propagation through nested
lists, artifact refs and source/base/head commit checks. If positional use is
supported, changing it is breaking. Revisit scope and risk before proceeding.
Avoid variadic forwarding or lint workarounds that obscure the signature.

Leave these interfaces unchanged.

- load_workflow(path) serves the CLI and graph renderer. load_ticket(path,
  workflow) serves the readiness CLI. Keep explicit state and schema-free
  workflow evaluation separate from structured ticket validation.
- strict_json(data) is used by the registry, ticket_git, ticket_context,
  research reuse and direct tests. Preserve bytes input and JsonError output.
- validate_planning(directory) and validate_ticket(directory) check package
  installation first and call check_planning(ctx). TicketContext.plan caches
  index_plan(ctx, revision). Only full validation calls validate_attempts(ctx).
  The validate CLI uses full validation. Preserve sorted, deduplicated
  diagnostics and offline, read-only behavior.

## Work and evidence by area

Use the inventory for AC1. For AC2, keep at most three positional parameters,
choosing keyword-only dependencies and named contextual arguments. Update
all private call sites in the same change. Keep direct functions. Extract
coherent checks where branch counts or nesting exceed policy. Track the
replacement and proof for each original site even if its function moves.

- attempts.py has 20 sites. Separate self-review checks from _implementation,
  binding and brief checks from _review, and route/policy checks from
  classification evidence collection. Keep the brief, independent, fallback
  anchor priority and revision/source filtering. Gather all worker identities
  before checking classifier freshness across attempts. Split synthesis
  resolutions from _merge_reviews and isolate merge-only validation from
  _action_decisions. Preserve candidate versus directly linked reports,
  specialist union, evidence-backed resolutions, exactly one classification,
  mixed attempt errors, and approved-only coverage. Test missing summary,
  pending versus classified evidence, retries, reused workers, wrong source,
  unresolved blockers, missing CI and rejected decisions in test_attempts.
- ticket_approvals.py and ticket_context.py govern effective approval history.
  Separate input pin collection from chronological replay, entry shape and
  revision checks from reuse content verification, and plan pin selection
  from revision validation. Keep sorted input keys, approval snapshots at
  plan time, revocations, declined reuse, original approval checks, both
  digest errors and source-before-target constraints. A missing source
  approval emits an error but does not by itself discard a matching pair.
  Test retained revisions, invalid pins, reuse and approval order in
  test_ticket_validation and test_validation_matrix.
- ticket_planning.py can separate record loading, ID indexing, story coverage
  and task/check coverage. Keep rendered-plan access before the incomplete
  record return, first duplicate ID retention, revision-local links, sorted
  missing checks and precise pointers. Exercise incomplete records, duplicates,
  dangling references and uncovered criteria through both validators.
- schema_registry.py can lift nested normalization into a private function.
  Keep pairs until duplicate detection, escaped pointers, exact Decimal
  handling, integer limits and exception translation. Run test_schema_registry,
  test_schema_installation and strict JSON CLI cases for invalid UTF-8,
  duplicate keys, nonfinite values, oversized numbers and repeatability.
- validation.py can parse one step separately and check completed names in
  a helper inside the existing error boundary. Preserve declaration order,
  duplicate detection before field parsing, actor errors, unknown dependencies
  before cycles, and first invalid completion with a path-qualified error.
  Run test_validation, test_cli, test_graph and test_example.
- Five test files cover 11 sites. Pytest injects fixture and parametrized
  values by name. Preserve names, IDs, cases and assertions while using
  keyword-only arguments. Update _diagnostic callers explicitly. Skip
  non-JSON files early in test_fixture_digest_references while retaining the
  full historical digest check. Compare collection before and after.

## Verification for AC1 through AC3

I matched each TODO line to the following annotation and compared its full
rule set with Ruff diagnostics at that line using the handoff environment,
--ignore-noqa --no-cache and both stable and dedicated preview passes.
All 41 sites matched 51 findings. Check the final diff against the inventory,
search for remaining TODOs, inspect all new ignores and confirm lint policy
and unrelated S603/S607 exceptions are unchanged. Stable Ruff treats
PLR1702 as external. A clean stable run alone cannot prove removal.

Run relevant tests before and after. Add characterization cases for gaps,
especially combined errors where tests currently assert only one matching
diagnostic. Compare exact path, pointer, message, CLI status, ordering and
unchanged input bytes. Run the four CI jobs as specified by AGENTS.md and
.github/workflows/checks.yml using Python 3.14 in a clean build environment.

```sh
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

The intended change is reversible by reverting code and tests. No schema,
authority, workflow, distribution or data changes are planned. Approval
and routing mistakes could admit invalid evidence or block valid tickets.
A fresh independent reviewer should examine these paths. Reassess under
docs/workflow.md if compatibility, operations or authority would change.

## Baseline inventory

| File | TODO | Annotation | Function | Rules |
| --- | --- | --- | --- | --- |
| src/workflow_kit/attempts.py | 36 | 37 | _load | PLR0917 |
| src/workflow_kit/attempts.py | 77 | 78 | _match_pin | PLR0917 |
| src/workflow_kit/attempts.py | 100 | 101 | _pin_record | PLR0917 |
| src/workflow_kit/attempts.py | 151 | 152 | _id_rows | PLR0917 |
| src/workflow_kit/attempts.py | 171 | 172 | _coverage | PLR0917 |
| src/workflow_kit/attempts.py | 183 | 184 | _references | PLR0917 |
| src/workflow_kit/attempts.py | 226 | 227 | _implementation | C901 |
| src/workflow_kit/attempts.py | 344 | 345 | _review_implementation | PLR0917 |
| src/workflow_kit/attempts.py | 395 | 396 | _report | PLR0917 |
| src/workflow_kit/attempts.py | 412 | 413 | _report_pin | PLR0917 |
| src/workflow_kit/attempts.py | 437 | 438 | _synthesis | PLR0917 |
| src/workflow_kit/attempts.py | 495 | 496 | _classification | C901, PLR0912, PLR0917 |
| src/workflow_kit/attempts.py | 607 | 608 | _review | C901, PLR0912 |
| src/workflow_kit/attempts.py | 684 | 685 | _council_record | PLR0917 |
| src/workflow_kit/attempts.py | 749 | 750 | _classifier_identities | PLR1702 |
| src/workflow_kit/attempts.py | 809 | 810 | _merge_reviews | PLR0912, PLR0917 |
| src/workflow_kit/attempts.py | 880 | 881 | _merge_coverage | PLR0917 |
| src/workflow_kit/attempts.py | 948 | 949 | _action_decisions | C901, PLR0912 |
| src/workflow_kit/attempts.py | 954 | 955 | _action_decisions | PLR1702 |
| src/workflow_kit/attempts.py | 1043 | 1044 | _decision_input | PLR0917 |
| src/workflow_kit/schema_registry.py | 90 | 91 | strict_json | C901 |
| src/workflow_kit/ticket_approvals.py | 49 | 50 | _replay | C901, PLR0912 |
| src/workflow_kit/ticket_approvals.py | 133 | 134 | _reuse_entry | C901, PLR0917, PLR0911 |
| src/workflow_kit/ticket_approvals.py | 260 | 261 | check_planning | C901 |
| src/workflow_kit/ticket_context.py | 114 | 115 | check_pins | PLR0917 |
| src/workflow_kit/ticket_planning.py | 33 | 34 | index_plan | C901, PLR0912, PLR0915 |
| src/workflow_kit/ticket_planning.py | 75 | 76 | links | PLR0917 |
| src/workflow_kit/validation.py | 93 | 94 | _steps | C901 |
| src/workflow_kit/validation.py | 96 | 97 | _steps | PLR1702 |
| src/workflow_kit/validation.py | 205 | 206 | load_ticket | PLR1702 |
| tests/test_attempts.py | 44 | 45 | _diagnostic | PLR0917 |
| tests/test_attempts.py | 261 | 262 | test_synthesis_requires_separate_worker | PLR0917 |
| tests/test_attempts.py | 308 | 309 | test_invalid_classification_retry | PLR0917 |
| tests/test_attempts.py | 424 | 425 | test_independent_merge_checks_required_review_evidence | PLR0917 |
| tests/test_attempts.py | 649 | 650 | test_council_merge_checks_required_review_evidence | PLR0917 |
| tests/test_ticket_contracts.py | 202 | 203 | test_fixture_digest_references | PLR1702 |
| tests/test_ticket_validation.py | 70 | 71 | test_strict_json_at_cli | PLR0917 |
| tests/test_validation.py | 85 | 86 | test_invalid_workflow | PLR0917 |
| tests/test_validation.py | 137 | 138 | test_invalid_state | PLR0917 |
| tests/test_validation.py | 171 | 172 | test_invalid_ticket_file | PLR0917 |
| tests/test_validation_matrix.py | 245 | 246 | test_decision_planning_pins_match_declared_revision | PLR0917 |

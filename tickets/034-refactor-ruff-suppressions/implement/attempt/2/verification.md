# Issue #34 implementation verification

Implementation attempt 2 covers code commit
`a5093956fa4f3c83e03dd396e7541502dbebf85d` on `codex/034-lint-sweep`.
[Revision 2](../../../plan.md) and its [product owner approval](../../../plan-approval.md)
are recorded at `6cc08172d5d1fd3cd8b87b3aece36750a655055a`. The revised
scope was published on [issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
before implementation. The host verified OpenAI `gpt-6.2-sol` with medium
reasoning effort for implementation. [Attempt 1](../1/verification.md)
and its [blocked self-review](../1/self-review.md) remain as recorded.

Only `src/workflow_kit/ticket_context.py` and
`tests/test_ticket_validation.py` changed after the revision 2 approval.
The adapter checks keyword names in arrival order and resolves one
optional revision before visiting the payload. The existing traversal
continues to pass the selected revision by name, so the change adds no
live frame at each level of recursion. The docstring states the
supported calls.

## AC1 and AC2

Reconciled every table row against the source at baseline
`13d437420e981e6aefd4d11f3bdfc4ce4f48481b`. Running both Ruff passes with
`--ignore-noqa` reproduced 46 stable diagnostics and five preview nesting
diagnostics at the 41 annotation lines. The base-to-head diff removes
all 41 TODOs and their associated annotations without adding any. On
the implementation, the same diagnostic inspection found only the
untouched `S603` in `scripts/check_types.py` and `S603` and `S607` in
`src/workflow_kit/ticket_git.py`. The Ruff policy, CI configuration,
lockfile, packaging and schema files match baseline.

The table uses baseline paths and line numbers. Both locked lint checks
cover every row, including code moved into helpers. The last column
gives behavioral checks.

| Baseline file | TODO / annotation | Rule(s) | Replacement | Behavior check |
| --- | --- | --- | --- | --- |
| `src/workflow_kit/attempts.py` | 36 / 37 | PLR0917 | Named schema at load sites | `test_skipped_implementation_attempt` |
| `src/workflow_kit/attempts.py` | 77 / 78 | PLR0917 | Named the reference and expected path and bytes | `test_retry_cannot_reuse_a_stale_plan_pin` |
| `src/workflow_kit/attempts.py` | 100 / 101 | PLR0917 | Named the reference and target at pin sites | `test_review_must_pin_its_own_brief` |
| `src/workflow_kit/attempts.py` | 151 / 152 | PLR0917 | Named each row key and allowed IDs | `test_duplicate_results_with_different_outcomes` |
| `src/workflow_kit/attempts.py` | 171 / 172 | PLR0917 | Named expected and actual coverage | `test_self_review_covers_the_revised_criterion_list` |
| `src/workflow_kit/attempts.py` | 183 / 184 | PLR0917 | Named referenced IDs and allowed IDs | `test_self_review_covers_the_revised_criterion_list` |
| `src/workflow_kit/attempts.py` | 226 / 227 | C901 | Extracted reviewer identity, coverage and check references into `_check_self_review` | `test_check_results_are_required_for_cited_ids` |
| `src/workflow_kit/attempts.py` | 344 / 345 | PLR0917 | Named the optional anchor in implementation selection | `test_review_must_pin_its_own_brief` |
| `src/workflow_kit/attempts.py` | 395 / 396 | PLR0917 | Named report role, implementation and plan | `test_council_reviewers_must_be_distinct` |
| `src/workflow_kit/attempts.py` | 412 / 413 | PLR0917 | Named the reference and allowed report map | `test_synthesis_requires_specialist_report` |
| `src/workflow_kit/attempts.py` | 437 / 438 | PLR0917 | Named the review, plan and implementation | `test_synthesis_requires_separate_worker` |
| `src/workflow_kit/attempts.py` | 495 / 496 | C901, PLR0912, PLR0917 | Kept head, profile, policy and retry checks in `_classification` and moved evidence checks to `_classification_evidence` and named context | `test_classification_retry_reports_all_failures_in_order` |
| `src/workflow_kit/attempts.py` | 607 / 608 | C901, PLR0912 | Extracted binding checks to `_review_binding` and kept brief, independent and fallback anchor order | `test_review_must_pin_its_own_brief` |
| `src/workflow_kit/attempts.py` | 684 / 685 | PLR0917 | Named review inputs and council identity collections | `test_council_reviewers_must_be_distinct` |
| `src/workflow_kit/attempts.py` | 749 / 750 | PLR1702 | Collected reported identities before checking all classifiers | `test_retry_needs_a_different_classification_worker` |
| `src/workflow_kit/attempts.py` | 809 / 810 | PLR0912, PLR0917 | Named merge context and extracted evidence-backed resolutions to `_merge_resolutions` | `test_council_merge_requires_evidenced_report_resolution` |
| `src/workflow_kit/attempts.py` | 880 / 881 | PLR0917 | Named classifications, evidence, plan and implementation in coverage calls | `test_review_checks_and_ci_must_agree_when_both_are_cited` |
| `src/workflow_kit/attempts.py` | 948 / 949 | C901, PLR0912 | Separated reference collection and merge-only validation | `test_merge_decision_cannot_mix_implementation_attempts` |
| `src/workflow_kit/attempts.py` | 954 / 955 | PLR1702 | Moved per-decision checks out of the decisions loop | `test_decision_cannot_be_reassigned_to_another_gate` |
| `src/workflow_kit/attempts.py` | 1043 / 1044 | PLR0917 | Named the ref, known records and result collections | `test_merge_decision_cannot_mix_implementation_attempts` |
| `src/workflow_kit/schema_registry.py` | 90 / 91 | C901 | Separated parsing from `_normalize_json` while retaining the decoding error boundary | `test_schema_registry.py`, `test_schema_installation.py`, `test_strict_json_at_cli` |
| `src/workflow_kit/ticket_approvals.py` | 49 / 50 | C901, PLR0912 | Extracted `_approval_pins` while keeping chronological replay and snapshots | `test_plan_approval_requires_research_effective_at_decision`, `test_research_withdrawal_replays_by_applicable_inputs` |
| `src/workflow_kit/ticket_approvals.py` | 133 / 134 | C901, PLR0917, PLR0911 | Separated entry shape and revision checks from byte/digest checks and named approved research | `test_reuse_checks_research_order_after_rehash`, semantic validation matrix |
| `src/workflow_kit/ticket_approvals.py` | 260 / 261 | C901 | Extracted `_check_plan_approvals` with the original research order | `test_issue_binding_uses_historical_ticket_and_repo_roots`, `test_later_research_withdrawal_keeps_the_order_of_earlier_decisions` |
| `src/workflow_kit/ticket_context.py` | 114 / 115 | PLR0917 | Resolved the legacy revision with typed collectors and keyword checks in call order | `test_check_pins_accepts_legacy_revision_and_nested_binding`, `test_check_pins_rejects_malformed_calls_before_reading_pins`, `test_decision_planning_pins_match_declared_revision` |
| `src/workflow_kit/ticket_planning.py` | 33 / 34 | C901, PLR0912, PLR0915 | Separated ID indexing, story coverage and technical coverage | `test_planning_reports_multiple_link_errors_in_order`, `test_planning_precedes_rendering` |
| `src/workflow_kit/ticket_planning.py` | 75 / 76 | PLR0917 | Named link field, target index and error path in `_links` | `test_planning_reports_multiple_link_errors_in_order`, `test_task_checks_can_split_criterion_coverage` |
| `src/workflow_kit/validation.py` | 93 / 94 | C901 | Extracted `_parse_step` and validated dependencies and cycles in the original order | `test_invalid_workflow`, `test_first_invalid_step_and_completion_take_precedence` |
| `src/workflow_kit/validation.py` | 96 / 97 | PLR1702 | Moved actor and prerequisite parsing out of the nested stage loop | `test_invalid_actor`, `test_first_invalid_step_and_completion_take_precedence` |
| `src/workflow_kit/validation.py` | 205 / 206 | PLR1702 | Extracted `_completed_steps` inside the original error boundary | `test_invalid_state`, `test_first_invalid_step_and_completion_take_precedence` |
| `tests/test_attempts.py` | 44 / 45 | PLR0917 | Named diagnostic messages at each call site | `test_attempts.py` full module |
| `tests/test_attempts.py` | 261 / 262 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_synthesis_requires_separate_worker` with identical collected IDs |
| `tests/test_attempts.py` | 308 / 309 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_invalid_classification_retry` with identical collected IDs |
| `tests/test_attempts.py` | 424 / 425 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_independent_merge_checks_required_review_evidence` with identical collected IDs |
| `tests/test_attempts.py` | 649 / 650 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_council_merge_checks_required_review_evidence` with identical collected IDs |
| `tests/test_ticket_contracts.py` | 202 / 203 | PLR1702 | Skipped non-JSON entries before traversing historical reference digests | `test_fixture_digest_references` for all stages |
| `tests/test_ticket_validation.py` | 70 / 71 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_strict_json_at_cli` with identical collected IDs |
| `tests/test_validation.py` | 85 / 86 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_invalid_workflow` with identical collected IDs |
| `tests/test_validation.py` | 137 / 138 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_invalid_state` with identical collected IDs |
| `tests/test_validation.py` | 171 / 172 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_invalid_ticket_file` with identical collected IDs |
| `tests/test_validation_matrix.py` | 245 / 246 | PLR0917 | Made fixture and parametrized arguments keyword-only | `test_decision_planning_pins_match_declared_revision` with identical collected IDs |

## AC3

The CPython 3.14.10 baseline collected and passed 489 tests. The final
code collected and passed 502 tests, including every baseline node in its
original order. All 13 added cases also passed when run against the
archived baseline: ten pin cases and one case each for multiple planning
diagnostics and CLI exit 1, loader error precedence and classification
retry diagnostics. The full suites cover retained pins, approval
revocations and reuse failures, attempt and merge evidence, strict JSON,
workflow limits and the installed wheel.

The pin tests call valid positional, mixed and named forms directly and
cover omitted revision, explicit `None`, retained revision and nested
binding. Malformed calls use a pin to a missing file and assert that the
pin hook was never called and diagnostics stayed empty. The same-Python
probe used a context that raises on attribute access. The malformed calls
all raised `TypeError` without accessing it.

The table gives the exact error suffixes. Each message starts with
`TicketContext.check_pins()`.

| Call fault | Baseline | Revision 2 |
| --- | --- | --- |
| Positional revision and `revision=None` | `got multiple values for argument 'revision'` | Same |
| Two positional revisions | `takes from 4 to 5 positional arguments but 6 were given` | Same |
| Two positional revisions and `revision=None` | `got multiple values for argument 'revision'` | Same |
| Positional `None`, then `revision=None, unknown=True` | `got multiple values for argument 'revision'` | Same |
| Positional `None`, then `unknown=True, revision=None` | `got an unexpected keyword argument 'unknown'` | Same |
| Unexpected `unknown` alone | `got an unexpected keyword argument 'unknown'` | Same |
| Duplicate `revision`, then duplicate `origin` | `got multiple values for argument 'revision'` | `got multiple values for argument 'origin'` |
| Missing `value` and unexpected `unknown` | `got an unexpected keyword argument 'unknown'` | `missing 1 required positional argument: 'value'` |
| Misspelled `revison` | `got an unexpected keyword argument 'revison'. Did you mean 'revision'?` | `got an unexpected keyword argument 'revison'` |
| Missing `value` alone | `missing 1 required positional argument: 'value'` | Same |
| Duplicate `origin` alone | `got multiple values for argument 'origin'` | Same |

The reflected signatures on the same interpreter were:

```text
Baseline: (self, origin: str, pointer: str, value: object, revision: int | None = None) -> None
Revision 2: (self, origin: str, pointer: str, value: object, *positional_revision: int | None, **keywords: Unpack[workflow_kit.ticket_context._PinKeywords]) -> None
```

`inspect.signature(...).bind` rejected all malformed examples on baseline.
On revision 2 it accepted examples with only revision arity or keyword
faults, including the misspelling. It still rejected examples with
a missing `value` or duplicate `origin`. The method rejected all examples.

## Locked checks

The final checks ran from a clean Git archive of the code commit on CPython
3.14.10 with uv 0.13.6, Ruff 0.17.7, mypy 2.4.1 and pytest 9.2.0. The
attached worktree is read-only inside the command sandbox, so the checks
used writable archives. The baseline's first online wheel build could
not resolve PyPI. Running the wheel build offline with the populated
cache succeeded. The final archive built the wheel offline before pytest.
Hosted CI remains pending publication.

| Local command | Result |
| --- | --- |
| `uv run --locked ruff format --check .` | Passed, 120 files formatted |
| `uv run --locked ruff check .` | Passed |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Passed |
| `uv run --locked python scripts/check_types.py` | Passed, 27 source files checked |
| `uv build --wheel --python 3.14 --out-dir "$scratch/prime"` | Passed, primed the isolated builder cache |
| `uv run --locked pytest` | 502 passed, including the installed-wheel case |

Implementation is complete. Separate self-review, independent review,
final classification and human merge approval are pending.

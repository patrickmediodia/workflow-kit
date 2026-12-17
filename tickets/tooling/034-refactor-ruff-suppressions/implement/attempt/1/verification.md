# Issue #34 implementation verification

Implementation attempt 1 covers commit
`bfc00c16ba1805cef3bf9b793462628b7131b355` on `codex/034-lint-sweep`.
The approved plan is `121e7a30099a2736e09d6573939b2ca517a31fa4`.
[Product owner approval](../../../plan-approval.md) was recorded at
`db97362687adf9c91d4e7b7da5fad56abec30e62`. The approved scope was published
on [issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
before implementation. The host verified OpenAI `gpt-6.2-sol`, medium
reasoning effort, for the implementation worker. Review, final
classification and human merge approval remain pending.

## AC1 and AC2

At baseline `13d437420e981e6aefd4d11f3bdfc4ce4f48481b`, both lint passes
with `--ignore-noqa` found all 51 inventoried diagnostics at the annotation
lines below. The equivalent checks on the implementation found only
`S603` in `scripts/check_types.py` and `S603` and `S607` in
`src/workflow_kit/ticket_git.py`. Those exceptions remain untouched. The
diff removes all 41 source and test TODOs and their 41 associated
annotations. It introduces no suppressions, and the Ruff policy, lockfile
and CI commands match the baseline byte for byte.

The paths and line numbers below refer to the baseline. Each row passed
both locked lint commands. The last column identifies behavioral coverage
included in both full-suite runs unless mentioned as a new comparison in AC3.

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
| `src/workflow_kit/ticket_context.py` | 114 / 115 | PLR0917 | Added a typed adapter for the legacy revision argument and normalized the chosen revision before traversal | `test_check_pins_accepts_legacy_revision_and_nested_binding`, `test_check_pins_rejects_duplicate_and_extra_revisions`, `test_decision_planning_pins_match_declared_revision` |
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

The baseline collected and passed all 489 tests. The implementation keeps
the same node IDs in the same order for those tests and adds five cases.
The five cases also passed with Python imports pointed to the archived
baseline source. They compare retained pin selection and binding
precedence, exact duplicate and excess positional revision errors, both
ticket validators and the CLI's exit 1 with sorted planning diagnostics,
the first loader failure in declaration order, and the simultaneous
classification retry diagnostics in sorted path and pointer order. They
also check that validation leaves inputs untouched.

`TicketContext.check_pins` still accepts an omitted revision, a fourth
positional revision and a keyword revision, including explicit `None`.
The narrow revision adapter reproduces the baseline error text for a
duplicate revision, excess positional arguments and a call combining
both. `inspect.signature` exposes the adapter's variadic positional
revision and keyword-only revision. A malformed call that supplies a
positional revision followed by `revision=None, unknown=True` reports
the unexpected keyword in the implementation, while the original
CPython binder reports the duplicate revision first. Those mixed
unsupported calls are outside the approved invocation forms. This
difference is recorded for independent review.

The locked checks ran in a disposable copy of the approved revision, with
the final patch compared byte for byte against the committed change. The
Python 3.14.10 environment used uv 0.13.6, Ruff 0.17.7, mypy 2.4.1 and
pytest 9.2.0. The wheel was built before pytest with clean build staging.
Hosted CI is pending publication.

| Local command | Exit | Result |
| --- | --- | --- |
| `uv run --locked ruff format --check .` | 0 | 110 files already formatted |
| `uv run --locked ruff check .` | 0 | Passed |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | 0 | Passed |
| `uv run --locked python scripts/check_types.py` | 0 | 27 source files checked |
| `uv build --wheel --python 3.14` | 0 | Primed the isolated wheel build cache |
| `uv run --locked pytest` | 0 | 494 passed |

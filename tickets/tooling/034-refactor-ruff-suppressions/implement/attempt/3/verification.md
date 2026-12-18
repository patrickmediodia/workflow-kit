# Issue #34 implementation verification, attempt 3

Implementation code is frozen at `fac5a1c9d06d05a6b2c49a1ecb1d478e54b3c5d7`.
Verified the checkout at `e63fd0fb0890824ea57436b2c94441f2d0ea56a8`
against base `13d437420e981e6aefd4d11f3bdfc4ce4f48481b` and prior frozen
source `a5093956fa4f3c83e03dd396e7541502dbebf85d`. The host verified
OpenAI `gpt-6.2-sol` at medium reasoning effort for implementation.
The [owner approval](../../../plan-approval.md) at
`6cc08172d5d1fd3cd8b87b3aece36750a655055a` covers plan revision 2. I
read the matching published boundary on
[issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34).

## Changes

- `ticket_context.py` selects the optional revision in the traversal
  frame for all valid calls. The helper runs only for malformed arguments
  and preserves the approved order and text of binding failures.
- The plan suggested named dispatch. Both recursive branches and the
  `ticket_approvals.py` replay fallback now pass the resolved revision
  positionally, matching baseline dispatch so positional-only overrides
  still work as required by AC3. The `pin` helper still receives the resolved
  revision by name. The traversal and replay order are unchanged.
- `test_ticket_validation.py` adds a subprocess test for each near-limit
  revision form and a regression for positional-only dispatch through
  list recursion, dictionary recursion, nested binding and approval replay.
- The [attempt 2 report](../../../review/attempt/2/independent-review.md.txt)
  is retained byte-for-byte from `6af99fb` with a `.txt` suffix so Ruff
  leaves the verbatim reproduction intact. `cmp` passed and both files
  have SHA-256 `3fda22d82ecb6aa8601f7d1955a0c4dcb27b2890267a03b87272d36e35cd321f`.

## AC1 and AC2

Audited every inventory row against the baseline file, exact TODO and
annotation line, and the rule codes from both Ruff passes with
`--ignore-noqa`. The 41 TODOs in 11 files cover 51 findings (46 stable
and five PLR1702). The candidate has zero targeted findings and no added
or moved suppressions. The only stable findings with ignores disabled are
the existing `S603` at `scripts/check_types.py:29` and `S603` and `S607`
at `src/workflow_kit/ticket_git.py:47` and `:48`. The preview pass has
zero findings. Ruff policy, CI, packaging, lockfile, schemas, skills
and workflow definitions match baseline.

The table uses baseline line numbers and includes the final replacement
in each affected area. Both locked lint checks cover every row.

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
| `src/workflow_kit/ticket_approvals.py` | 49 / 50 | C901, PLR0912 | Extracted `_approval_pins` while keeping chronological replay, snapshots and positional fallback dispatch | `test_plan_approval_requires_research_effective_at_decision`, `test_research_withdrawal_replays_by_applicable_inputs`, `test_check_pins_dispatches_revision_positionally` |
| `src/workflow_kit/ticket_approvals.py` | 133 / 134 | C901, PLR0917, PLR0911 | Separated entry shape and revision checks from byte/digest checks and named approved research | `test_reuse_checks_research_order_after_rehash`, semantic validation matrix |
| `src/workflow_kit/ticket_approvals.py` | 260 / 261 | C901 | Extracted `_check_plan_approvals` with the original research order | `test_issue_binding_uses_historical_ticket_and_repo_roots`, `test_later_research_withdrawal_keeps_the_order_of_earlier_decisions` |
| `src/workflow_kit/ticket_context.py` | 114 / 115 | PLR0917 | Resolved valid revisions in the traversal frame with typed collectors and reported invalid keywords in call order | `test_check_pins_accepts_legacy_revision_and_nested_binding`, `test_check_pins_rejects_malformed_calls_before_reading_pins`, `test_check_pins_preserves_recursion_depth`, `test_check_pins_dispatches_revision_positionally`, `test_decision_planning_pins_match_declared_revision` |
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

On CPython 3.14.10, fresh top-level processes tested lists and dictionaries
at depths 3, 997, 998 and 999, each with omitted, positional and keyword
revision. The baseline and fix both returned through depth 998 and gave
`RecursionError: maximum recursion depth exceeded` at 999 in all six
combinations. The prior source failed at 998 in all six combinations.
The override regression checks the exact call sequence and selected revision
for list and dictionary children and for the approval replay fallback. The
four new cases fail against the prior source and pass against both the
baseline code and the fix.

The malformed-call probe used a context that raises on attribute access
and a dict payload that raises on traversal. All 15 calls raised
`TypeError` without touching either. Standalone missing, duplicate,
unexpected and excess errors retained baseline text. Excess positional
revisions plus keyword revision report the duplicate. For positional
revision `None` and `2`, a leading `revision` keyword reports the duplicate
and a leading `unknown` keyword reports the unexpected argument. All 15
outcomes and reflected binding results match those on `a5093956`.

The same approved differences from baseline reproduced. A duplicate
`revision` paired with duplicate `origin` now reports the duplicate
`origin`. Missing `value` paired with unexpected `unknown` reports the
missing `value`. Unexpected `revison` retains the unexpected argument
text and drops the interpreter spelling suggestion. The reflected optional
parameter changes from `revision=None` to the typed collectors, so
`inspect.signature(...).bind(...)` accepts certain excess or unexpected
revision inputs that the method rejects.

The baseline passed 489 tests and the candidate passed 506, retaining
all 489 original case IDs in their original order. All 17 new cases
pass when overlaid on baseline code. These include retained-pin and
approval replay behavior, ordered planning and classification diagnostics,
CLI exit 1, loader precedence, and the new depth and dispatch coverage.

| Locked check | Result |
| --- | --- |
| `uv run --locked ruff format --check .` | Passed |
| `uv run --locked ruff check .` | Passed |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Passed |
| `uv run --locked python scripts/check_types.py` | Passed, 27 source files |
| `uv build --wheel --python 3.14` | Built the baseline and candidate wheels before pytest |
| `uv run --locked pytest` | Baseline 489 passed in 39.56s. Candidate 506 passed in 39.71s, including wheel installation |
| `git diff --check 13d4374..HEAD` | Passed |

The implementation step is complete. Self-review and fresh independent
review use these frozen inputs. Final classification, publication, hosted
checks and the human merge decision are pending.

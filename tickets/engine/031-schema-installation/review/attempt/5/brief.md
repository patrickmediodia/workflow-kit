# Issue #31 attempt 5 review brief

Review the frozen corrected source for [draft PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33)
using [approved revision 1](../../../plan.md) (SHA-256
`e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647`).
Review against both the plan's complete acceptance criteria and the trusted
workflow. See the [approval record](../../../plan-approval.md), [bounded
manual correction authorization](../../../implement/attempt/5/authorization.md),
[implementation summary](../../../implement/attempt/5/summary.json),
[self-review](../../../implement/attempt/5/self-review.json) and [integration
and checks](../../../implement/attempt/5/integration.md). The correction
addresses the remaining blockers in [attempt 4 synthesis](../4/synthesis.json).

## Frozen inputs

```sh
trusted=82f0cf937a2ac2a4412e68013cdd0acbdcd9430f
candidate=698ff340bdb7154d9f1f204b1f7ab2fdc301a2e4
before_merge=0fbc027d8e9b8929bf71f2486b7f4d190a38e03d
published=9fdb761e8db810130badb3851a8d107d58d32451
uri_fix=e5355ea1d89d251904fd6589cf24462e266c545c

git show "$trusted:AGENTS.md"
git show "$trusted:docs/workflow.md"
git show --no-patch --format='%H %T %P' "$candidate"
git --no-pager diff --no-ext-diff --no-renames --full-index --binary "$trusted" "$candidate"
git --no-pager diff --no-ext-diff --no-renames --full-index --binary "$before_merge" "$candidate"
git --no-pager diff --no-ext-diff --no-renames --full-index --binary "$published" "$uri_fix"
```

| Input | SHA-256 |
| --- | --- |
| Full trusted-main to source candidate diff | `bc28a6a048d07b0731a7682208fedea63be6d5a53f6d9e73e311fa73c53f96ba` |
| First parent to source candidate integration diff | `10b344924a7921d6ee5530d16b4bf31ac8a3e0676ab45372194ea1efcbd5d4ee` |
| Published revision to URI correction diff | `2a729c17712a757c2e04fa10e4d7e9231e9fa3e46349e077a82dcd0308c63b80` |
| Trusted AGENTS.md | `6f0a3e5b6aeb9f6e833d9b6ff8aeabe7a2e5c887be9d5eb30d6d9eb1f2527420` |
| Trusted docs/workflow.md | `c3dee877d4a71749b31799e59568085e72a3146cc3e8129ce1b167d4c49c918e` |
| Attempt 4 synthesis.json | `1a50033575d0bd0cd09e634e96832022528509f5b352a1a7c4a9bc4eae377f39` |
| Candidate tests/test_schema_registry.py | `3d57df09ac01f6aa94c7f4b8815aae0aba0eb0ec5fb8153d14a73450f5faab29` |
| Candidate tests/test_schema_installation.py | `e03e1a8cef76e20cdcb3f4b114dcb74a44a346fa9db7ad8efd1b5b24f9d00e46` |

## Criteria and evidence to assess

Evaluate every approved criterion. Trace the full diff and verify the scope
of any reused evidence before relying on it. Review the URI corrections and
the merge resolutions in depth, including their effects on prior fixes.

| Criterion | Coverage and current evidence |
| --- | --- |
| AC-001 | Compare build mapping, lock and canonical tree across revisions. Prior [attempt 3 synthesis](../3/synthesis.json) verified the editable, direct and sdist-rebuilt cases. Mapping, lock and inventory are unchanged since attempt 4. Fresh direct build matched all 17 names, exact bytes and IDs and 80 references with 37 unique wheel entries and no tracked symlinks. |
| AC-002 | Verify unchanged editable and wheel source mapping. Attempt 3 verified the edit and restore experiment and old wheel isolation. Carry that unchanged-scope evidence forward for review. A fresh three-mode installed run remains part of V-005. |
| AC-003 | Inspect normalization of scheme spelling and opaque per-resource keys at the `referencing` boundary. Reproduce C1-A4-001 and the shared C2-A4-001/C3-A4-001 for both reference keywords, separate and embedded resources, neighbor controls and exact static/dynamic fragments. Also exercise unused targets, pointer escaping, formats, strict numbers, sorting and absence of fetching or private key leakage. Run `tests/test_schema_registry.py`. |
| AC-004 | Run `tests/test_schema_installation.py` for exact sorted relative diagnostics, preflight before ticket reads through both APIs and CLI, and recovery. Include Council A's copied workflow fixture with an unused mixed-case reference and the two prior ZIP regressions verified in attempt 4. The canonical files and fixed inventory are unchanged. |
| AC-005 | Use the full locked suite, including `tests/test_ticket_validation.py`, `tests/test_validation_matrix.py` and the installation tests. Verify CLI status, streams and readiness on faulty and restored packages and the conditional impact of Council A's fixture. Attempt 4 recorded 166 guarded compatibility observations matching #27. The freshness check for the complete installed comparison belongs to V-005. |

The focused run uses the following two selectors. Run both together with the
two candidate test files. The 28 new cases turn from 18 failures and 10
passing controls on the published revision to all passing on the candidate.
The prior selector adds 15 passing URI and ZIP regression cases.

```sh
new='reference_resource_identity or missing_empty_authority_target or unused_mixed_case_reference'
prior='uri_references_select_the_exact_local_resource or relative_ids_use_the_same_uri_resolution or unused_reference_does_not_fall_back_to_similar_id or interrupted_zip_member_read_precedes_ticket_reads or unavailable_zip_directory_precedes_ticket_reads'
uv run --locked pytest -q tests/test_schema_registry.py tests/test_schema_installation.py -k "$new or $prior"
```

The common local check set uses uv 0.13.12 and Python 3.14. The implementation
ran these checks on the exact source freeze, with a prepared offline cache.

```sh
uv sync --locked --python 3.14
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

## Review and decision rules

Give every independent council reviewer the same source revision, brief,
checks and approved criteria. Apply the same verdict rules. Reviewer focus
assignments may guide extra probes. Each council member assesses every
criterion and can report findings anywhere. Specialists review the same
revision and return separate packaging and offline validation verdicts.
Attempt 4 reports describe prior inputs and supply reproduction and
unchanged-scope evidence. Attempt 5 approvals are pending.

For each criterion record pass, fail or unverified with evidence, reproduction
and gaps. Record reviewer identity, actual verified settings, measured time
and reported token usage and cost, or unavailable for missing values. Apply
the trusted workflow's approved, changes requested and blocked verdicts.
Keep independent reports private until finalized. Independent synthesis
reconciles findings, changed inputs and dissent. A confirmed defect or
missing required evidence blocks approval. Require all three current
council approvals and both current specialist approvals.

After review, the approved plan requires independent V-005, the four hosted
Ubuntu 26.04 cold-cache jobs, fresh final risk classification against the full
trusted-base diff, a separate human review artifact and a separate designated
human merge decision. The owner authorized this bounded manual correction.
An open blocker or further rework requires escalation under that decision.

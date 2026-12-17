# Issue #31 attempt 6 review brief

Review the frozen candidate for [draft PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33)
using [approved plan revision 1](../../../plan.md) and its
[approval](../../../plan-approval.md). Use the
[bounded manual authorization](../../../implement/attempt/6/authorization.md),
[integration record](../../../implement/attempt/6/integration.md),
[implementation and checks](../../../implement/attempt/6/summary.json), and
[implementer self-review](../../../implement/attempt/6/self-review.json).

## Frozen inputs

```sh
trusted=ac310bfd1b976bf5c64672bb23585b602c56d7e3
prior_trusted=82f0cf937a2ac2a4412e68013cdd0acbdcd9430f
candidate=567d3df0560c9be0cd7452a90079038c5cc0a152
prior_candidate=698ff340bdb7154d9f1f204b1f7ab2fdc301a2e4
published=0fc5ee4001614a6e5b4b38a914aa69dc0926d8fc
integrated=3ea067a029f8556c3b1cd8d95c697e437d235981

git show "$trusted:AGENTS.md"
git show "$trusted:docs/workflow.md"
git diff --exit-code "$prior_trusted" "$trusted" -- AGENTS.md docs/workflow.md
git show --no-patch --format='%H %T %P' "$candidate"
git --no-pager diff --no-ext-diff --no-renames --full-index --binary "$trusted" "$candidate"
git --no-pager diff --no-ext-diff --no-renames --full-index --binary "$prior_candidate" "$candidate"
git --no-pager diff --no-ext-diff --no-renames --full-index --binary "$published" "$integrated"
git --no-pager diff --no-ext-diff --no-renames --full-index --binary "$integrated" "$candidate"
```

| Input | Identity |
| --- | --- |
| Candidate tree | `3e70c05baa097ef12ea9ea7456c5979cca1c892d` |
| Approved plan SHA-256 | `e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647` |
| Trusted-main to candidate binary diff SHA-256 | `149602e85642973508360b8042704394450528a82b6ea322074b9d90995aacc4` |
| Attempt 5 source freeze to full candidate binary diff SHA-256 | `014588df7d9a9eb1ec264668c93281481a2b98a5358066b1f2a0fd43050a152c` |
| Integration binary diff SHA-256 | `01d55506eb89abbe36222b82cab5034a25e98ab54296af520574eaad87b2963d` |
| Correction binary diff SHA-256 | `a2544153f8a0e3edeaa7b91fe6ec829c1e389ed3f1c0cc64737e301ed3db6e87` |
| Trusted AGENTS.md SHA-256 | `6f0a3e5b6aeb9f6e833d9b6ff8aeabe7a2e5c887be9d5eb30d6d9eb1f2527420` |
| Trusted docs/workflow.md SHA-256 | `c3dee877d4a71749b31799e59568085e72a3146cc3e8129ce1b167d4c49c918e` |
| Attempt 5 synthesis SHA-256 | `82c1a55ff22c7527229d0e7e1abe1787987da9f9b691aee77ca59beb968d6652` |
| Candidate test_schema_registry.py SHA-256 | `4872af605911f5c5d8c5dbd7f3c1e0a2646f572e91194fafd2bf506d05b98a61` |

The `src tests` path-limited diff from the attempt 5 source freeze is
byte-identical to the correction diff. Later evidence commits are outside the
source freeze. Review proposed policy-file edits using policy from trusted
main.

## Criteria and evidence to assess

Evaluate all five criteria in the approved plan and inspect the full diff.
[Attempt 5 synthesis](../5/synthesis.json) recorded full council agreement
on AC-001, AC-002, AC-004 and AC-005, with one AC-003 blocker. Use those
findings and checks for their recorded inputs and verify the scope of any
evidence reuse.

| Criterion | Current focus and earlier evidence |
| --- | --- |
| AC-001 | Inspect build mapping, lock, canonical tree and wheel inventory. Attempt 3 established editable, direct wheel and sdist-rebuilt wheel coverage. The mapping, lock and schema bytes are unchanged by the correction. The new direct wheel has 37 unique entries, all 17 exact schemas, 80 references and no tracked symlinks. |
| AC-002 | Inspect source mapping and verify the scope of attempt 3's edit, restore and wheel isolation experiment. Fresh three-mode installed V-005 remains required. |
| AC-003 | Resolve the shared C1-A5-001/C2-A5-001/C3-A5-001. Verify exact public `oneOf` and `not` messages for `$ref` and `$dynamicRef` with local pointers and separate resources. Probe embedded IDs, mixed-case schemes, authorities, fragment selection, type and format checks, escaped pointers, caller literals, stable ordering and no fetching. Confirm the opaque string value still selects unchanged keys. |
| AC-004 | Run the installation suite for exact preflight diagnostics, repair and recovery through both APIs and the CLI. Include unused mixed-case targets and earlier ZIP interruption and directory failures. The mapping and inventory are unchanged. |
| AC-005 | Review byte-matched frozen #27 CLI/API capture and locked suite. Verify validation exits, streams and readiness against damaged and restored packages. Independent full installed comparison belongs to V-005. |

Run the frozen candidate with the locked Python 3.14.10 and uv 0.13.12
environment and a prewarmed cache. Keep the runtime network guards active.

```sh
uv sync --locked --python 3.14
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked ruff check --config lint.preview=true --select PLR1702 .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest -q tests/test_schema_registry.py -k reference_diagnostic
uv run --locked pytest -q tests/test_schema_registry.py tests/test_schema_installation.py
uv run --locked pytest
```

Repeat the two [attempt 5 selectors](../5/brief.md#criteria-and-evidence-to-assess)
for the 43 prior URI and ZIP cases. To reproduce red, archive the attempt 5
source into a disposable directory and run the exact candidate test file
using its isolated `src` as `PYTHONPATH`. Confirm the imported
`schema_registry` module comes from the archive. The `reference_diagnostic`
selection on the attempt 5 source produces ten repr-only failures and the
literal-preservation control passes. On the candidate all 11 pass.

## Review and decision rules

Give every independent council reviewer the same frozen inputs, this brief,
criteria, checks and verdict rules. Each reviews every criterion and may
raise findings anywhere. Focus assignments for additional probes are public
rendering and literal preservation, URI and fragment selection, and
installation and CLI parity. Keep original reports private until final and
obtain independent synthesis. Packaging and offline validation specialists
provide separate verdicts on the same candidate.

For each criterion record pass, fail or unverified, with evidence,
reproduction and gaps. Record verified actual worker settings, measured
elapsed time and available reported usage and cost. Apply the trusted
policy's approved, changes requested and blocked verdicts. A confirmed
blocker or missing required evidence blocks approval. Require three current
council approvals and both current specialist approvals.

After review, independent V-005, four current hosted cold-cache Ubuntu
26.04 jobs, fresh classification on the full trusted-base diff, a separate
human review artifact and the designated owner's merge decision remain
required. Attempt 6 is one bounded manual correction. A blocker or further
rework requires escalation to the owner.

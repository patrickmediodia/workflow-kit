# Attempt 5 integration with trusted main

GitHub returned commit `82f0cf937a2ac2a4412e68013cdd0acbdcd9430f` as
both `refs/heads/main` and the merge commit of [PR #36](https://github.com/patrickmediodia/workflow-kit/pull/36).
A fetch of that ref returned the same object. Its parents are previous
trusted main `908d87d721f754d09f78ff7a9e10ff742b0a77f3` and #36
head `d507ce52cc100c61924887a53fba08c5d0f5e871`. The source candidate
`698ff340bdb7154d9f1f204b1f7ab2fdc301a2e4` has first parent
`0fbc027d8e9b8929bf71f2486b7f4d190a38e03d` (the attempt 5 URI
correction and evidence) and second parent the fetched main. The candidate
tree is `bae3a303016469505bea3c892d04c03bddcf2383`.

## Integration changes and self-review

- The merge conflicted in README and `ticket_schemas.py`. README and
  AGENTS.md describe both Ruff passes, the mapped strict type check and
  wheel-cache preparation. Trusted AGENTS.md defines coding standards and
  dispatch policy. The candidate's AGENTS.md changes only the handoff
  commands and their build preparation. The candidate preserves trusted
  `docs/workflow.md` byte-for-byte.
- `ticket_schemas.py` remains the attempt 5 bridge to installed contracts.
  Its former decoder on main now lives in `schema_registry.py`, with
  main's named integer precision limit and its existing targeted C901
  suppression linked to #34. The merge reproduced the previously tested
  combined pyproject configuration, resolving duplicate per-file tables
  from the automatic merge. Both Ruff passes and the scoped test ignores
  from main survive. The mapped package keeps its existing N999 exception.
- Integration lint changes in `schema_registry.py` extract inventory
  scanning and the declaration, anchor and reference passes, consolidate
  schema-check failure returns, make extra private arguments keyword-only
  and replace assertions with explicit internal type guards. Reviewed
  call sites keep the same inventory and diagnostic ordering, lexical bases,
  anchor identity, working resource keys and preflight behavior. The mapped
  type-check script has a targeted S603 annotation for its fixed invocation
  of the current interpreter. Test edits name fixed values and use scoped
  test lint annotations.
- Python 3.14 ASTs of the other six production modules changed by this
  merge match their first-parent ASTs. All #35 ticket evidence is identical
  to trusted main. `uv.lock` and the canonical schema tree match both
  parents. The package inventory module matches the first parent.
  `git diff --check` passes against both parents. The non-#35 patch
  from the first parent matches the previously tested disposable integration
  byte-for-byte. The merge includes only lint integration and #31 fixes.

The [pre-integration handoff](summary.json) and [self-review](self-review.json)
retain the original URI analysis, checks and authorization. The final tests
use the same cases with lint-only edits. The locked suite and paired runs
below check the combined source. Independent review and V-005 remain pending.

## Checks on the frozen source

Fedora 42 x86-64, CPython 3.14.10, uv 0.13.12 and Ruff 0.17.7. Used a
detached source worktree with symlinks disabled and a prepared offline uv
cache. All candidate checks used the exact merge commit. The wheel probe
compared archive entries and source bytes with trusted main.

| Command or probe | Result |
| --- | --- |
| `uv sync --locked --offline --python 3.14` | 34 resolved, 33 checked |
| `uv build --wheel --offline --python 3.14 --out-dir ../wheel` | Isolated direct build succeeded |
| Direct wheel inventory | 37 unique entries, with 17 exact schema files, IDs and 80 relative refs. Candidate has no tracked symlinks |
| `uv run --locked ruff format --check .` | 88 files already formatted |
| `uv run --locked ruff check .` | Passed |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Passed |
| `uv run --locked python scripts/check_types.py` | Passed across 27 files |
| Focused new and prior URI and ZIP tests from the [shared brief](../../../review/attempt/5/brief.md) | 43 passed in 2.80s |
| `uv run --locked pytest` | 478 passed in 58.64s |

The separate trusted-main worktree passed locked sync, Ruff format, both
Ruff lint passes and its plain strict mypy command across 21 files. For the
red comparison, a temporary detached worktree at published
`9fdb761e8db810130badb3851a8d107d58d32451` used only the two final test
files copied over and loaded the baseline registry from that worktree. Of the
28 new cases, 18 failed and 10 controls passed, with pytest exit 1. See the
[shared brief](../../../review/attempt/5/brief.md) for the selection and file
hashes. All 28 cases and 15 prior regressions passed on the merge commit.

Local log SHA-256 digests

```text
0e8875b6c474ca3639d7a7112ea95c546141b46dca674c9c33d3e55821b32afe  format.log
82b3e6a6c090a57601d22943bd23fca9218d1031dbe5a7b754092f9a156b4f18  lint.log
82b3e6a6c090a57601d22943bd23fca9218d1031dbe5a7b754092f9a156b4f18  nesting.log
843649a0230c7553c8b57e66c604afb1635f102a7f73c9dd914713d9f01fff0f  mypy.log
14a5977438f1b6c5cbdb151b8d7f21ee738f615dbd60f33f62d626dfcbcc5fc8  focused.log
ed89fa773406153a0dd3ad4805a5a7eac7e944fd5615c6f2f42359e30cc5ff9b  pytest.log
c5a59535e04e79141fca736e50a1cf041704bdc5e3694e30935fe54c17e2d66e  wheel-inventory.log
25af3afd817c44d014338e808c380d81f2f37d67a3096c4458f706510f980f90  trusted-main.log
ff5572e313ea89216295113276a6a34b44c5d8a2320313e29f0c9251aee757ef  red-setup.log
dfc5ac607df5d841c87791e95a12cbbfff9b48d28e3f54b8646ec00f97098161  red.log
```

Implementation settings verified in the source session's metadata and active
turn context. OpenAI gpt-6.2-sol medium, session
`01a28302-d480-74c0-a7fe-29414594236f`, turn
`01a28302-dcff-7d23-be81-4b4ad86e1650`. At the 08:02:10.497 UTC token
checkpoint on 2026-12-17, about 200 s had elapsed since session start. The
reported cumulative session usage was 1,222,448 input tokens (1,160,717
cached) and 5,241 output tokens (216 reasoning), 1,227,689 total. Final turn
totals and cost are unavailable.

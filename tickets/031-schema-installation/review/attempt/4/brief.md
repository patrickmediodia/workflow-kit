# Issue #31 manual rework review

Review the three confirmed findings in
[attempt 3 synthesis](../3/synthesis.json) against the changes since the draft
PR revision, `0c812af5809507829348decced4b26a17c6b9b4f`. The
[approved revision 1 plan](../../../plan.md) has SHA-256
`e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647`.
The owner authorized one bounded manual rework under that plan after the
automatic attempts ended. The [implementation handoff](../../../implement/attempt/4/summary.json)
records the authorization and earlier
[deferral](../3/owner-decision.md). See the
[self-review](../../../implement/attempt/4/self-review.json) for local evidence.

```sh
trusted=908d87d721f754d09f78ff7a9e10ff742b0a77f3
published=0c812af5809507829348decced4b26a17c6b9b4f
brief=tickets/031-m325a-schema-installation/review/attempt/4/brief.md
candidate=$(git log -1 --diff-filter=A --format=%H -- "$brief")
git diff "$published" "$candidate"
git show "$trusted:AGENTS.md"
git show "$trusted:docs/workflow.md"
```

## Review the changed behavior

- **URI resolution, AC-003–005.** Test both reference keywords against
  distinct resources whose URIs differ by an empty path segment. Include an
  empty segment in the path and in the base, an absolute dotted path, a
  relative embedded ID, a custom rootless scheme and a missing unused target
  with a similar URI installed. Check valid and invalid records, preserved
  dynamic selection and exact static anchors, and no remote access.
- **ZIP member read, AC-004–005.** A short member read produces a stable
  unreadable-resource diagnostic named for the schema through both APIs and
  the CLI. Confirm preflight comes before ticket reads, and retry after
  restoring normal reads.
- **Resource directory access, AC-004–005.** Remove or invalidate the
  workflow ZIP after import and before the first registry lookup. Check the
  relative schema directory diagnostic and retry after restoration. Check that
  readiness commands retain their output and parse errors retain their own
  diagnostics.

AC-001 and AC-002 passed attempt 3. Confirm the schema inventory and build
configuration do not appear in the delta and preserve the earlier evidence
for that scope. A clean direct wheel check and exact compatibility comparison
are recorded in the implementation handoff. Full independent V-005 and hosted
Ubuntu 26.04 cold-cache CI are still pending.

Use uv 0.13.12 and Python 3.14 with the locked environment. Run the full
suite, including the two test files for the registry and installation.

```sh
uv sync --locked --python 3.14
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python scripts/check_types.py
uv run --locked pytest
```

Return verdicts on the three fixes and report any affected acceptance
criteria, coverage gaps or disagreements. The trusted workflow still requires
fresh applicable review, synthesis and a separate classification. The
classifier receives the full change against the trusted base
(`git diff "$trusted" "$candidate"`) and the prior and current evidence.
The owner decision permits this manual rework. Further changes after it
require another decision. The human review artifact and merge approval remain
pending.

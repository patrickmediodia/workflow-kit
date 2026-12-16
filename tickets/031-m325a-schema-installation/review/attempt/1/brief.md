# Review brief for issue 31, attempt 1

Review the implementation and every acceptance criterion in the
[approved revision 1 plan](../../../plan.md). Use the
[plan approval record](../../../plan-approval.md),
[implementation handoff](../../../implement/attempt/1/summary.json) and
[implementation self-review](../../../implement/attempt/1/self-review.json).
The plan's SHA-256 is
`e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647`.

The trusted `main` base is
`908d87d721f754d09f78ff7a9e10ff742b0a77f3`. The reviewed head is the commit
that introduces this brief and the implementation. Find it on the issue
branch and review that tree.

```sh
base=908d87d721f754d09f78ff7a9e10ff742b0a77f3
brief=tickets/031-m325a-schema-installation/review/attempt/1/brief.md
reviewed_head=$(git log -1 --diff-filter=A --format=%H -- "$brief")
git diff --stat "$base" "$reviewed_head"
git diff "$base" "$reviewed_head"
git show "$base:AGENTS.md"
git show "$base:docs/workflow.md"
```

## Run the checks

Use uv 0.13.12 with Python 3.14. Confirm the uv on `PATH` has that version
because the installed-wheel test also invokes uv. Start with a clean checkout.
To measure a cold run, point `UV_CACHE_DIR` to an empty disposable directory.

```sh
uv --version
uv sync --locked --python 3.14
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python scripts/check_types.py
uv build --wheel --python 3.14
uv run --locked pytest
```

In a disposable second checkout, add an unimported workflow module containing
`should_be_text: str = 17` under `workflows/software-development/`. Repeat
`uv run --locked python scripts/check_types.py` and confirm exit 1 with an
assignment error in that module.

For distribution verification, use a disposable clone with
`git -c core.symlinks=false checkout "$reviewed_head"`. Run
`uv sync --locked --python 3.14` for the editable installation. Build with
`uv build --wheel --python 3.14` and `uv build --sdist --python 3.14`. Run
the wheel build again from the unpacked sdist with the original source moved
aside. Install each wheel in a separate
environment provisioned with `uv sync --locked --no-dev --no-install-project`
and `uv pip install --offline --no-deps`. Run the installed commands outside
the source tree. Compare the schema filenames, bytes, IDs and relative
references to the canonical files at the base commit. Confirm 17 unique
files and 80 references per artifact. Edit the canonical ticket schema, check
that the next editable process sees the edit and the wheels retain the original
behavior, then restore the file and rerun.

For compatibility, use the base revisions of `tests/test_validation_matrix.py`,
`tests/fixtures/contracts/v1/`, `docs/workflow.md` and `examples/`. Materialize
each staged or faulty ticket with the real local commit pins from the matrix.
Run the CLI, `validate_planning` and `validate_ticket` against the same
fixtures on the base and reviewed head. Compare CLI exit, stdout and stderr,
both APIs' ordered diagnostic strings and the input snapshots. Repeat for
the nine stages, 43 structural faults, 13 semantic faults, eight planning-pin
cases and an absent unpinned `plan.md`. Check `status`, `next`, `graph` and
CLI usage. Test publication, plan edit and retry with retained Git history.
Deny network during validation and allow downloads only to prepare the
disposable environments.

The base inventory snapshot SHA-256 is
`47859af2772fd06839a7a18917f96b918bbc9242f5b5256213311e76823cea27`.
The base, editable checkout and installed direct-wheel comparison captures
all have SHA-256
`720dc4e34254fde10eb3b361a32e555c5956f01df4902fbe173c074456af2ab5`.
The handoff records the check results, timings and available local evidence.

## Review requirements

Evaluate the full diff and mark each acceptance criterion pass, fail or
unverified. Cite reproduction commands and gaps. Reviewers give their
original verdicts to the host for private collection before synthesis. The
Elevated route requires three independent council verdicts and separate
packaging and offline validation specialist verdicts. Use a separate
synthesizer and fresh final classifier. Independent V-005, the hosted
Ubuntu 26.04 cold-cache jobs and the product owner's separate merge approval
are pending at this freeze.

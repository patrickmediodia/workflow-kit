# TASK-005 and TASK-006 · Verification and history retention

Verified the implementation at `dbbb759210d9562d3a82b75fe2ace44940f42967`
in separate full, non-shared local clones. The cutover's parent and exact
recorded source is `11dd0d857e425dcab5728bd1c3b644c1b55719e3`.
The [move map](../../../../../moves.json) and [ledger](migration-ledger.json)
bind the source directory names to the grouped tree.

## V-009 · Real tickets and original approval

Validated #38 and #42 with local Git history before and after grouping.
Each call exited 0 with empty output. The original flat path in
`ticket.json#/decisions/2/inputs/5` for #38 still binds the grouped
overview to SHA-256
`14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb`.
That reference uses SHA-256 in the working tree even though the decision
has an enclosing `sourceCommit`. Appending trial bytes to the grouped
overview in a disposable clone caused exit 1 and a digest mismatch at
that exact decision pointer and original flat path. Restored the trial
file before running reversal.

## V-010 · Locked checks and wheel

Ran these in order from an initially clean full clone using CPython
3.14.10 on Linux. The wheel build used a separate output directory and
primed the isolated builder before pytest.

| Command | Result |
| --- | --- |
| `uv run --locked ruff format --check .` | Passed, 156 files |
| `uv run --locked ruff check .` | Passed |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Passed |
| `uv run --locked python scripts/check_types.py` | Passed, 35 sources |
| `uv build --wheel --python 3.14` | Passed |
| `uv run --locked pytest` | Passed, 611 tests |

Installed runtime dependencies from the lock and the fresh wheel offline
in an isolated environment. Confirmed that the module loaded from the
environment's `site-packages`. Ran the installed entry point in separate
clones outside the source worktree. It found #38 in the flat clone and
all 19 directories in the grouped clone. Validated flat #38 and grouped
#38 and #42 with local history. The wheel SHA-256 was
`b17ba4c47c432285771daac38c34ad49ae91053af67543d749193c19b9cb0e28`.

Hosted CI for the reviewed source is pending PR publication. Local and
installed-wheel results above passed.

## V-011 · Reversal

Reverted the cutover commit in a disposable full clone while retaining
lookup and pin compatibility. The resulting tree at
`0217ba976b05b266f109f0d03a367e80362023cb` was byte-identical to the
pre-move source in `git diff --exit-code`. Rechecked all 363 Git and disk
files and modes, the link audit, the #005 original blob, all 19 flat
lookups and both offline ticket validations. The restored literal #38
overview matched the original digest, with the cutover map absent.

Once later work depends on grouped paths, stop for a reviewed inverse
migration. Inventory those paths and pins and carry forward later
decisions, attempts and additions. Restore literal paths, the prior map
state and live links together before removing compatibility.

## V-012 · Preserve the exact source in canonical history

Use a GitHub **merge commit** into `main`. The host verified
`allow_merge_commit=true` for
[the canonical repository](https://github.com/patrickmediodia/workflow-kit).
The repository permits squash and rebase, so the publication worker must
explicitly use the merge-commit strategy. Confirm the reviewed head
contains the exact source in the map and reconfirm availability of this
merge method before merging. Stop if the strategy or source changes.
Independent durable retention would require its own verification.

Verified that the exact source commit is an ancestor of the implementation
head and that both descend from base
`bb7ad32d85fed47e1cd0e2484b5d83875c826ecd`. Simulated three results in
isolated bare remotes and cloned using ordinary full fetch settings over
`file://`. The clones had no shared object store, alternates, shallow or
partial history, or added fetches.

| Simulated result | Exact object | Source ancestor of `origin/main` |
| --- | --- | --- |
| Merge commit `f0876f7631fc7b1287e40d25f47aedf62b5c4644`, only `main` published | Verified | Yes, exit 0 |
| Squash `5e7437a1703853969e5584cec7c2fd457f88cb53`, only `main` published | Absent, exit 128 | Failed, exit 128 |
| Squash with source reachable only through `ephemeral` | Verified while fetched | Failed, exit 1 |
| New clone after deleting `ephemeral` | Absent, exit 128 | Failed, exit 128 |

The positive clone verified the original flat #38 overview at the exact
source commit against the authorized SHA-256. The squash and temporary-ref
cases therefore fail the retention requirement under ordinary cloning.

**Post-merge AC-016 is pending.** The publication worker must repeat the
[approved fresh-clone procedure](../../../plan.md#verify-the-published-history-after-merge)
against the canonical network URL after the actual merge. Record the
merged revision, fetched durable ref and tip, exact source object and
ancestry, and original digest. Escalate any reachability or checksum
failure to the repository maintainer and repeat in a new clone after
repair.

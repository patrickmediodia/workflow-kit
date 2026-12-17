# Workflow Kit #35 independent Standard review

- Issue #35, draft PR #36, approval revision 2, review attempt 2.
- Trusted base `908d87d721f754d09f78ff7a9e10ff742b0a77f3`. Frozen head `b8c1c81fcafc11cefa6d2f406b3717e97bc9c66d`.
- Reviewer session `01a282f7-21c9-7d13-b022-4603582034e6`. The dispatching host verified OpenAI, `gpt-6.2-sol`, high reasoning effort.
- **Approved for the reviewed implementation.** No blocking findings. Hosted execution remains separate required evidence for AC1. The workflow requires a separate human merge decision.

I read the trusted `AGENTS.md`, `docs/workflow.md` and `docs/design.md`, as well as the approved revision 2 plan, approval and both implementation handoffs. The revised and archived plan hashes match the recorded approval. The archived revision 1 plan also matches the file at `6162388823a7cdd40e0f0e890031c05f79f7dc1e` byte for byte. I checked the base-to-head diff and ran separate local probes on the frozen inputs. `git diff --check` passed.

## Acceptance criteria

| Criterion | Outcome | Evidence |
| --- | --- | --- |
| AC1 | Pass locally. Hosted evidence tracked separately. | Locked Ruff 0.17.7 `--show-settings` gave 457 trusted base codes, 520 stable codes at the frozen attempt 1 revision with preview off, and 566 with preview on. The candidate ordinary set exactly matched those 520, retained all 457 base codes and included `PLR0917` and `RUF100`. The second pass contained exactly `PLR1702`. The ordinary set's sorted LF-separated SHA-256 was `db2d37ea159af062d7e32b16971e08132fd40afbe7cd8f5ca42e2678e28247f1`. The 45 codes in attempt 1 OBS1 and `PLR0913` were absent from both passes. Both configurations showed complexity 10, nesting 3, positional limit 3 and formatter preview disabled. Restoring only the Ruff lint command to its base form made the parsed workflow equal to base. This confirms the four job names, other commands, triggers, permissions, setup and pins in the file are preserved. The checked-in ruleset and lockfile match base byte for byte. Local check outcomes appear below. |
| AC2 | Pass | Mirrored fixtures in `src/`, `src/tests/` and `tests_reference/` produced `C901`, `PLR0915`, `PLR0917`, `PLR2004`, `S101`, `S603` and `S607` in ordinary lint. The identical files at `tests/` and `tests/nested/` produced only `PLR0917` in ordinary lint. All five paths produced exactly `PLR1702` in the dedicated pass. Passing control fixtures at `src/` and `tests/` exited 0 in both passes. |
| AC3 | Pass | Verified complexity 10 versus 11, nesting 3 versus 4, three positional arguments plus four keyword-only arguments versus four positional arguments, and 50 versus 51 statements. Verified assertion, named constant versus literal, and fixed argv with absolute executable versus dynamic argv and partial executable behavior. The prior frozen preview flagged `B024` and `UP042` on the ABC and Enum controls, and both current passes accepted the same source. Isolating F401 showed the two urllib imports pass in stable lint and preview flags the second import. Ran the exact YAML matrix command in disposable Bash using the locked environment. Clean input exited 0 with two successful passes. An unused import exited 1 in ordinary lint before nesting. Depth 4 alone exited 1 only in nesting. Both defects together exited 1 after ordinary lint and before nesting. |
| AC4 | Pass | Extracted the ordered check commands from README and AGENTS and compared them to the matrix, including both Ruff invocations. The documented commands matched. AGENTS covers named constants, environment-specific configuration, duplication, simplicity, keyword-only direct dependency injection and verification before handoff. Ruff owns lint settings. The trusted design's Google docstrings, 80-column formatting and strict mypy remain configured. |
| AC5 | Pass | Comparing normalized ASTs across all 12 Python changes found only the substitution of the named 4300 limit after discarding comments. Signed decimal exponents 4298 and 4299 returned identical integers in both decoders. Both signs at 4300 and 4301 rejected with pointer `/number` and message `JSON number exceeds supported precision`. Running both passes with `--ignore-noqa` on the frozen head produced 48 stable diagnostics and five nesting diagnostics, with every code matched to the exact existing line annotation and every annotation matched. The same passes over base Python source using the candidate config differed only by the base's extra `PLR2004` for 4300. Verified rationale and TODO placement. A stale ordinary `# noqa: F401` continued to fail with `RUF100`. |

Suppression totals were `C901` ×10, `PLR0911` ×1, `PLR0912` ×6, `PLR0915` ×1, `PLR0917` ×28, `PLR1702` ×5, `S603` ×1 and `S607` ×1. The exact nesting lines were `src/workflow_kit/attempts.py:750` and `:955`, `src/workflow_kit/validation.py:97` and `:206`, and `tests/test_ticket_contracts.py:203`. The two Git exceptions describe intentional executable lookup through PATH, fixed subcommands, separate argv, a scrubbed Git environment and absence of a shell. The rest have line-specific TODO(#34) references with cleanup type.

## Findings and gaps

- No code, standards, accepted-scope or verification-record defects found.
- Stable Ruff accepts the external `PLR1702` code by design. The dedicated rule pass checks violations, and the exact row comparison verified each existing exception at handoff. Stable `RUF100` still catches stale ordinary annotations.
- The checked-in workflow and ruleset were independently verified. A separate worker is verifying hosted run 49949108094. No GitHub mutations or branch changes were made.

## Local execution

Python 3.14.10, Ruff 0.17.7, local uv 0.13.6, mypy 2.4.1 and pytest 9.2.0. `uv run --locked` was run with a writable local uv cache and offline mode. Ruff format passed for 68 files, both Ruff checks exited 0, and strict mypy passed for 21 source files. The disposable fixture tests used the lock-validated environment with installation skipped to keep the frozen clone's environment stable. Probe program and results are under `/tmp/wk35-review-independent.ps57u1/probe.py` and `/tmp/wk35-review-results.8NAX6u/`.

The full locked pytest suite passed, 370 tests in 40.92 seconds. Initial runs
were blocked during the wheel fixture's offline setup by uncached dependency
wheels. Using a writable copy of the populated local uv cache resolved the
setup failure, and both the targeted wheel fixture and the complete rerun passed.

## Measured review execution

- Elapsed time 4m 34s from review start through completed checks.
- Reported token usage unavailable.
- Reported cost unavailable.

# V-005 final verification for Workflow Kit #31

**Attempt 6 passed.** Verified source `567d3df0560c9be0cd7452a90079038c5cc0a152` and tree `3e70c05baa097ef12ea9ea7456c5979cca1c892d` after council, specialist and synthesis approval. The trusted review base was `ac310bfd1b976bf5c64672bb23585b602c56d7e3`. Compatibility used the frozen #27 merge `908d87d721f754d09f78ff7a9e10ff742b0a77f3`. The SHA-256 of approved plan revision 1 was `e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647`.

| Check | Result |
| --- | --- |
| V-001 · Distribution and editable schema | In a clean checkout with symlinks disabled, built a direct wheel and sdist and rebuilt a wheel with the source trees masked. Each archive contained the 17 canonical schema files exactly once, with bytes and IDs unchanged across #25, #27 and trusted main and all 80 relative references intact. Both wheels had identical payload bytes in all 37 members. Each installed package resolved from its expected location. Editing the canonical ticket schema affected the next editable process. Both prebuilt wheels stayed healthy, and restoring the schema restored editable behavior. |
| V-002 · Offline schema registry | The full suite included 85 registry cases covering ticket-independent Draft 2020-12 resolution, nested and dynamic references, unused and non-schema targets, URI and date-time formats, exact numeric behavior, escaped pointers and public diagnostics. Tests guarded against sockets, DNS and retrieval. |
| V-003 · Installation diagnostics and compatibility | The full suite included 35 installation tests covering isolated faults across the inventory, damaged ZIP resources and format registration. Each installed mode returned the same missing-synthesis diagnostic from both Python APIs and CLI with malformed ticket bytes, and recovered after restoring the inputs. Each mode preserved status, next, graph and readiness based on explicit completed steps. Planning accepted an absent unpinned plan and full validation required it. |
| V-004 · Locked checks | Local Ruff format, both Ruff lint commands, strict mypy over 27 files and all 489 pytest tests passed. The offline pytest wheel-prime command passed with the prepared cache. A deliberate mapped `contracts.py` assignment failed with exit 1 and `[assignment]`. The file was restored and its bytes matched the freeze. |

All three installed modes matched #27 byte for byte on nine staged overlays, 43 structural failures, 13 semantic failures, 11 supplemental cases and lifecycle observations. Each mode matched 65 exact CLI, planning API and full API tuples and preserved input bytes with real local Git pins. The installed runs exercised publication, plan edit, retry, retained-input removal and restore. Socket and Git transport probes confirmed the guards, and subsequent socket audit logs were empty.

| Installation | Installed commands | Runtime |
| --- | ---: | ---: |
| Editable checkout | 234 | 110.058 s |
| Direct wheel | 247 | 192.189 s |
| Wheel rebuilt from the sdist | 247 | 192.696 s |

Local verification ran on Fedora 42 x86-64 with CPython 3.14.10, uv 0.13.12, Git 2.54.0, bubblewrap 0.10.0 and isolated setuptools 84.2.1. The hosted test merge `55aa895e020815a76bfe3ecd771e9e02fef6dffc` had the same file tree as the frozen source. Its four Ubuntu 26.04 jobs used CPython 3.14.4 and uv 0.13.12 with setup-uv caching disabled. Ruff format, Ruff lint, mypy and pytest finished in 8, 9, 11 and 44 seconds, respectively, under the ten-minute limit. The pytest job primed the isolated wheel builder and passed 489 tests. [Hosted Checks run](https://github.com/patrickmediodia/workflow-kit/actions/runs/50033773644)

The original driver ran for 274.55 seconds. Its final Git assertion found a zero-byte untracked `PanGPA.log` after all three installed runs had exited successfully. Both binary Git diffs were clean. I preserved the log and verified the contents and executable modes of all 382 tracked files against the frozen tree, then confirmed an empty Git status. An additional private probe needed a syntax correction before all three modes passed. The evidence includes both initial logs and the recovery results.

The verifier ran on OpenAI `gpt-6.2-sol` with high reasoning effort, verified from live session and turn metadata. Session `01a283a3-6022-7e82-a590-e800c5939a7a` reached the report checkpoint in 742.306 seconds. The JSON contains the available cumulative token snapshot. Final token usage and cost were unavailable. The three-mode installed matrix covers Fedora x86-64. Windows, macOS, other architectures and installed-mode testing on Ubuntu were outside this run. The hosted checks cover the frozen tree. CI on a later evidence-only PR head needs its own confirmation.

The [machine-readable report](v005-verification.json) records checks, hashes and worker settings. The [raw evidence archive](v005-evidence.tar.gz) retains distribution files, inventories, baseline captures, per-mode transcripts and hosted logs. Its SHA-256 is `3f50d61a5d4c1b47ffd75704db3a9a192d9d1aaf9e6c1b0af1fa66ae1d2a12b4`.

# Issue #31 paused after three review attempts

**Owner decision pending.** The approved Elevated plan and
[trusted retry policy](../../../../../docs/workflow.md#evidence-and-retries)
cap automatic review rework and reclassification at three council attempts.
Attempt 3 reached that cap with confirmed blockers. The review applies to
`733d451fbf9d6a369f4066ab9c96c83eadc07eb4` against trusted base
`908d87d721f754d09f78ff7a9e10ff742b0a77f3`. The
[approved plan](../../../plan.md) is revision 1, SHA-256
`e0019a49764b6ec98f367b2b45cf418097dc29705b356770d687bf48939e8647`.

Attempt 2 addressed exact static anchor targets, decimal divisibility,
schema-keyword placement, unreadable ZIP members and missing package modules.
Attempt 3 fixed lexical reference scope in embedded and dynamic-anchor schemas,
simple CoAP and S3 relative resolution, invalid Unicode anchor pointers and
additional archive read failures. The latest locked suite passed 435 tests.
The guarded compatibility capture matched the trusted baseline byte for byte.
These checks covered the existing fixtures, while the reviewers reproduced
failures with additional local inputs. [Attempt 2 rework](../../../implement/attempt/2/summary.json) · [Attempt 3 rework](../../../implement/attempt/3/summary.json)

| Finding | Observed impact |
| --- | --- |
| URI resolution, AC-003–005 | The resolver collapses empty path segments, so both reference keywords can silently choose a different installed schema or miss the intended one. An unused missing target can pass preflight when the single-slash variant exists. Council B also documented absolute dot segments and relative paths under a custom rootless scheme. |
| ZIP member read, AC-004–005 | An interrupted schema member read can raise `EOFError` from both APIs. The CLI aborts without naming the schema. |
| Resource directory access, AC-004–005 | An archive that becomes unavailable after its module is imported can fail during `importlib.resources.files()`, before inventory validation. Both APIs raise and the installed CLI produces a traceback. |

The synthesis passes AC-001 and AC-002 and fails AC-003 through AC-005.
All three council reviewers and the offline validation specialist requested
changes. The packaging specialist approved the build and installation behavior
it exercised. Its report leaves generic registry evaluation and fresh installed
archive-damage checks outside its coverage.
[Council A](council-a.json) · [Council B](council-b.json) · [Council C](council-c.json) · [Offline validation](specialist-offline-validation.json) · [Packaging](specialist-packaging.json) · [Synthesis](synthesis.json)

## Owner decision

- Return to planning and approve a revision with a URI conformance matrix and
  resource failure tests covering acquisition through member decoding. A
  narrower registry contract would need explicit scope approval.
- Authorize one bounded manual rework under the existing criteria. Require
  regression tests for the confirmed cases and fresh review evidence.
- Defer or close #31 with the recorded findings and leave the roadmap milestone
  open.

Independent V-005, hosted Ubuntu 26.04 cold-cache CI, final classification, the
human review artifact and the separate merge decision remain pending.

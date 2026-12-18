# AC-007 remediation for review attempt 2

[Review attempt 2](review/attempt/2/synthesis.json) identified two
remaining AC-007 defects. The remediation is pinned to `89e5d0fd91f4ffd5288dcdece192a2e23b82d43e`.
Both earlier review attempts remain archived.

Legacy `issueUrl` validation now checks the entire raw value against the
locked RFC 3986 URI grammar before splitting it. The existing raw
control and whitespace checks, HTTP(S) and hostname requirements,
explicit port validation, and issue path and number checks still apply.
Valid percent-encoded path, query and fragment components still bind. Bad escapes in any of those components or in the
authority produce the existing field-specific malformed metadata
diagnostic.

A filesystem scan wraps both OS errors and value errors with the
repository-relative scan path and the original failure reason. This
covers Windows reparse points and wrong file kinds. A scan error still
wins over a candidate from another location. The Windows wheel job now
checks the native linked and wrong-kind root diagnostics as well as
both kinds of failed domain enumeration.

The focused suite passed all 34 cases on the changed source. The new
tests caught six malformed URIs and one pathless directory diagnostic
on the prior reviewed source `69767ad95f36c24740af91a4d970a02946018604`.

All six locked Linux checks passed from the clean committed source.
The full checks also passed in a separate Git clone with the exact patch. Pytest passed 628 tests and skipped the Windows-only
junction case. Native Windows execution of the corrected assertions
remains pending. The [reviewed move map](../../moves.json), approved
revision 2, workflow state and prior evidence retain their recorded bytes.

## Remaining decision

AC-016 requires verification from a fresh clone of the canonical
repository after the actual merge. The v1 merge approval validator
requires every cited criterion to pass before merge. AC-016 remains
unverified. Renewed review dispatch awaits the approved resolution.

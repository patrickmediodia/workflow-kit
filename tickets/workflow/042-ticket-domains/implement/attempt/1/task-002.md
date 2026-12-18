# TASK-002 · Offline issue directory lookup

Implementation attempt 1 follows [approved revision 2](../../../plan-approval.md).
The host verified OpenAI `gpt-6.2-sol` at medium reasoning effort for the
implementation worker, session `01a284c5-092a-7f00-9fb0-8dba08f77741`. The
[TASK-001 baseline](task-001.md) is committed at `b13e3e1`. This slice covers
AC-003 through AC-008 and is ready for its implementation handoff.

## Changes

- `src/workflow_kit/cli.py` selects the current directory and handles
  `workflow find ISSUE` arguments and output. It loads the software-development
  lookup module only when running `find`.
- `src/workflow_kit/files.py` supplies directory enumeration and optional
  regular-file reads with descriptor-relative, no-follow access to each path
  component. Only absence of the final metadata entry is optional.
- `workflows/software-development/ticket_find.py` owns the directory naming and
  search depth, canonical number matching, complete enumeration, collision
  ordering, strict metadata parsing and issue binding checks.
- `tests/test_cli.py` exercises the installed entry point and injects directory
  enumeration and metadata access failures through the command.

## Verification

| Check | Result |
| --- | --- |
| V-002 | Passed for flat and grouped tickets with absent, legacy and published v1 metadata. Covered exact output, canonical padding, issue 1000 and decoys at excluded depths or with invalid names or file types. |
| V-003 | Passed for usage errors, absent issues and roots, all collision layouts, injected enumeration and read failures, linked or malformed metadata, and inconsistent issue bindings. |
| V-004 | Passed. The explicit `next`, `status` and `graph` commands matched the TASK-001 output lengths and SHA-256 exactly. Direct `validate` passed for flat and grouped v1 fixtures and rejected incorrect basenames in both. Lookup preserved the legacy bytes and validator response. |
| Current inventory | All 19 numbered roots returned their exact flat directory and empty stderr. The live #38 and #42 validators exited 0 with empty output. |
| Isolated installation | The fresh wheel, installed with locked dependencies offline, located and validated a published v1 fixture in each layout from disposable directories outside the source tree. |

The locked format check, Ruff lint, Ruff PLR1702 check, strict mypy and
wheel build passed under Linux and CPython 3.14.10.
The complete locked pytest suite passed all 576 tests in 71.21 seconds.

The filesystem implementation uses platform support for directory
descriptors and `O_NOFOLLOW`. Linux was verified. Other platforms were
outside this run. Systems without the required flags receive a lookup error.

## Remaining work

TASK-003 through TASK-006, the cutover, stage summary, structured checks
and self-review are pending. V-010 still requires final candidate checks,
including the grouped ticket with the reviewed map and local history.

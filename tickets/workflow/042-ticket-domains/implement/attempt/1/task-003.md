# TASK-003 · Preserve repository pins across the move

The host verified OpenAI `gpt-6.2-sol` at medium reasoning effort for
implementation session `01a284cc-6b12-7101-98a3-a877cf04d4dd`. This continues
[approved revision 2](../../../plan-approval.md).

The repository validator reads a canonical flat citation using directory
descriptors and no-follow flags. Absence permits one exact map entry for
the original path and SHA-256. The regular target must match the citation's
digest. The map's source commit identifies the pre-move tree for readers.
The diagnostic retains the original citation and pointer. Git and
ticket-local pin handling remain independent of the move map.

- V-005 passed in the pin tests, including error injection for unreadable
  files, non-file inputs, literal precedence, strict map decoding and
  no-follow reads of map and target components.
- V-006 passed in the validation matrix with pre- and post-move Git trees,
  valid and duplicate stable IDs, and missing history and paths. The
  existing historical-object failure tests also passed.
- Targeted pytest passed all 81 cases. Ruff, the nesting check and strict
  typing passed. Offline literal validation of issues #38 and #42 passed.

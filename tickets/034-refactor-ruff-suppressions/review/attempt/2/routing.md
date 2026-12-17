# Issue #34 review attempt 2 blocked

The [independent review](independent-review.md.txt) passed AC1 and AC2.
Both AC3 regressions fall within the [approved revision 2](../../plan-approval.md)
requirement to preserve valid calls. Return to implementation attempt 3.

- Restore the baseline recursion threshold for nested values. Compare the
  reported depth probe in fresh processes under the same interpreter.
- Preserve positional revision dispatch to positional-only overrides in
  list and dictionary recursion and the approval replay fallback.

Add regression coverage and rerun the required checks against the corrected
source. Attempt 2 implementation and self-review evidence is stale for the
correction. Repeat self-review and independent review on the new inputs.
Classification and publication remain blocked.

The raw report retains the bytes pinned at `6af99fb`. The `.txt` suffix
preserves the verbatim Python reproduction when Ruff formats Markdown.

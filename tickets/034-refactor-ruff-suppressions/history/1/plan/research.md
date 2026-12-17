# Issue #34 research handoff

Research approval is pending. The owner requested the sweep after #36 and
#33 in ticket 035's plan approval. That record approves the lint rollout.
The following findings concern the subsequent sweep.

At main revision 13d437420e981e6aefd4d11f3bdfc4ce4f48481b,
[issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34)
targets 41 temporary TODOs across six source and five test files.
Twenty occur in src/workflow_kit/attempts.py. The 51 rule occurrences
include 28 positional argument counts, ten complexity limits, six branch
counts, five nesting limits, one return count and one statement count.

Recommend preserving behavior while removing all 41 TODOs and their
suppressions. Use direct functions, keyword-only dependencies and focused
helpers where the current coding standards support them. Check positional
callers before changing signatures. Preserve diagnostic ordering, failure
handling and entry points. Leave unrelated S603/S607 exceptions, lint
policy and roadmap scope unchanged. Broad ignores would hide regressions.
Moving the same complexity to new helpers would defeat the sweep.

Use the existing tests as a baseline and supplement gaps in affected
failure paths. Trace each original location through the change and inspect
for displaced suppressions. Ticket 035's plan explains why the stable pass
cannot identify stale PLR1702 annotations. Run both lint passes, formatting,
strict types and pytest with wheel cache priming as documented in AGENTS.md.
Recommend Standard review with a fresh reviewer given the concentration
of control flow in validation. Reassess if compatibility or authority changes.

Sources include AGENTS.md, docs/design.md, docs/workflow.md, pyproject.toml,
tickets/035-enforce-python-lint/plan.md and its plan-approval.md.

The product owner decides whether to proceed with this scope. After that
decision, separate workers may draft user stories and explore the technical
approach in parallel under examples/workflow.yaml.

# Enforce Python lint and coding standards in CI

The product owner approved the coding standards and Ruff rollout on the
current main branch, plus disposable acceptance probes and the existing
locked checks. The published issue records the user stories and acceptance
criteria. [Issue #35](https://github.com/patrickmediodia/workflow-kit/issues/35)

| Criterion | Approved implementation and verification |
| --- | --- |
| AC1 | Add Ruff's `S`, `C90`, `PLR` and explicit `PLR1702` selections. Ignore `PLR0913` and retain `PLR0917`. Set complexity to 10, nested blocks to 3 and positional parameters to 3. Limit preview to lint and explicit preview rules. Run the four existing locked CI commands. |
| AC2 | Exempt only `S101`, `S603`, `S607`, `PLR2004`, `PLR0915` and `C901` under `tests/**`. Verify matching on mirrored paths. |
| AC3 | Exercise passing and failing snippets for security lint, complexity, nesting, positional parameters, the named literal and the test exceptions. Keep probes disposable and record their results. |
| AC4 | Add coding and handoff standards to `AGENTS.md` with Ruff configuration in `pyproject.toml`. |
| AC5 | Give the JSON precision threshold a name and verify the previous boundary and error. Explain narrowly scoped Git subprocess suppressions. Mark other pre-existing violations on their individual lines for the follow-up. Preserve runtime behavior, test logic and dependency versions. [Issue #34](https://github.com/patrickmediodia/workflow-kit/issues/34) |

The Standard route applies because the rollout intentionally changes which
future contributions pass CI. The scope is bounded and compatible with the
application, with existing code and test logic retained. The change leaves
approval authority in place and is reversible by reverting the configuration,
guidance and targeted annotations. Run the full locked checks and criterion
probes, self-review, obtain one fresh independent review and a fresh final
classification, then obtain the existing human merge approval. Schema packaging
belongs to [issue #31](https://github.com/patrickmediodia/workflow-kit/issues/31).

# CLI help through the workflow

This is a fictional Python 3.14 CLI project. Issue #12, PR #34, the branch,
worker identities, evidence and approvals below are illustrative. `B` denotes
the reviewed base commit, `R1` the first implementation head, `R2` and `R3`
successive fixes, and `M` the merge commit. A real handoff records full commit
SHAs, accessible evidence links, actual worker settings and actual human
decisions. Follow the adopted [workflow rules](../../AGENTS.md) at every gate.

The project's `report --format` parser accepts `text` and `json` and defaults
to `text`. Its help fails to describe the supported formats.

## 1. Dispatch

The orchestrator reads project instructions and previously recorded decisions.
In this example the project requires an independent review and, for changes to
public CLI help, an additional CLI compatibility specialist. No further choice
is needed. The planning dispatch uses the existing
[planner role](../../adapters/codex/agents/planner.toml), if available.

- Scope — issue #12, help for the existing output-format argument.
- Inputs — base `B`, parser, CLI tests, project guidance and role decisions.
- Expected handoff — plan, risk, scope, US/AC/INV, checks and review requirements.
  Before proposing the plan, research applicable industry leaders' official
  guidance, with versions, relevance, alternatives, rationale and any gaps.
- Settings — the project record requests provider P, model X, medium effort.
  The illustrative host execution record `planner-01` attests provider P,
  model X, medium effort for this specific dispatch.

**Incomplete dispatch** — the role file lists model X but there is no
execution record. The execution settings remain unverified. Resolve applicable
configuration or arrange a separate manual handoff with verified settings
when the project requires them. Keep that required dispatch pending. Apply
the same settings checks when dispatching each later fresh worker.

## 2. Planning handoff

Status — Completed. Scope is the existing help text; supported arguments,
output, defaults and authority remain unchanged. The worker proposes Standard
risk because the help behavior changes and new regression checks are needed.
An independent reviewer and the project's CLI specialist are required.

- Documented guidance — [Python 3.14 argparse choices](https://docs.python.org/3.14/library/argparse.html#choices)
  validates accepted argument values and supplies choices to generated help.
- Local inspection at `B` — the parser already specifies its choices and
  default. Custom help currently describes the format only generically.
- Recommendation — share the parser's existing choices with generated help.
  Manually listing values in a second help string is easy but can drift as
  choices change. The built-in choices syntax preserves validation and avoids
  duplicated values. No external dependency is required. No research gaps
  identified for this bounded example.

| ID | Requirement | Planned check |
| --- | --- | --- |
| US-1 | As a CLI user, I want help to describe the supported output formats so I can select a valid format. | AC-1, AC-2 |
| AC-1 | Help lists text and JSON as supported formats. | Invoke `report --help` and inspect its format option. |
| AC-2 | Help lists only formats the CLI accepts. | Compare the format option to accepted values, execute both advertised choices, reject an unsupported choice. |
| INV-1 | In every valid CLI configuration, the default output format is supported. | Exercise each valid configuration without an explicit format and compare its default with its allowed choices. |

Implementation and rollback are bounded to the help and tests. After the
orchestrator checks the research, mapping and risk, the designated human
authorizes publication of this plan in the fictional issue #12. The publication
worker records the plan before implementation begins, using the
[issue template](../../.github/ISSUE_TEMPLATE/task.md) if adopted.

**Incomplete plan** — a direct dispatch omitted official research, or the
planner listed AC-2 without an acceptance check. Return to planning, require
the missing research and mapping, and keep implementation pending. A plan
change also needs the prescribed publication authorization and recorded update.

## 3. Implementation and self-review

Fresh implementer `impl-01` receives the recorded plan, base `B` and scope.
On branch `12-document-cli-help` it returns revision `R1`, a link to the actual
`B..R1` diff, and check output. The illustrative parser change is:

```diff
 parser.add_argument(
     "--format",
     choices=("text", "json"),
     default="text",
-    metavar="FORMAT",
     help="output format",
 )
```

Removing the custom metavar permits argparse to render `{text,json}` in the
help option. The full implementation diff also adds regression tests for
help and both supported inputs.

| ID | Self-review at R1 |
| --- | --- |
| AC-1 | Pass — option line displays `--format {text,json}`. |
| AC-2 | Unverified — accepts both values; unsupported-choice regression check is absent. |
| INV-1 | Unverified — default observed in one of two valid configurations only. |

The worker uses the [handoff template](../../templates/handoff.md) or equivalent
and reports partial evidence, with the two checks outstanding. The implementation handoff is blocked on these checks. Separate verification
and review can assess the supplied evidence and identify missing checks, while
change readiness remains pending.

**Incomplete handoff** — an assertion that help changed, without the actual
diff or revision, cannot be verified. Ask the implementer for the current
diff against the agreed base and check output.

## 4. Verification

A separate verifier `verify-01` inspects the actual `B..R1` diff and runs
the agreed checks against `R1`. With the optional
[acceptance-verification skill](../../skills/verify-acceptance/SKILL.md)
or its rubric, the worker maps US-1 to AC-1 and AC-2 and records the following.

| ID | Result at R1 | Current evidence |
| --- | --- | --- |
| AC-1 | Pass | Help output lists both formats. |
| AC-2 | Unverified | Tests execute both choices; no test for unsupported choice. |
| INV-1 | Unverified | Default tested only in the ordinary configuration. |

Project-mandatory checks pass. The verifier identifies the absent checks and
returns them for resolution. This is a completed assessment with outstanding
acceptance evidence; readiness remains pending.

**Incomplete verification** — claimed pass from a previous branch revision,
or test output with no current revision association. Mark the corresponding
requirements unverified and rerun the check against the reviewed head.

## 5. Full independent review

A fresh independent reviewer `review-01` receives the agreed issue, actual
full `B..R1` diff, `R1` and verification report `verify-01`. This first review
covers the entire proposed change. The
[review template](../../templates/review.md) or equivalent records:

- Reviewed base `B`, head `R1`; mode full; both endpoints verified.
- Risk — Standard, unchanged. Project-specific CLI specialist also required.
- Verdict — changes requested.

| ID | Result | Evidence |
| --- | --- | --- |
| AC-1 | Pass | Actual help output and new help test at R1. |
| AC-2 | Unverified | Actual diff/tests exercise accepted values only. |
| INV-1 | Unverified | Second valid configuration not exercised. |

| Finding | Severity | Impact and remedy | Disposition |
| --- | --- | --- | --- |
| F-1 | Blocking | AC-2 lacks evidence for rejecting unsupported values. Add regression test comparing advertised and accepted choices and rejection of `yaml`. | Open |
| F-2 | Blocking | INV-1 lacks evidence for the second valid configuration. Exercise the default in both configurations. | Open |

No other findings within this review scope. The reviewer needs the complete
intervening changes and current check results before reassessing the findings.

**Incomplete review** — a summary of changes without the actual full diff,
or no reviewed base or head. Keep review pending until the actual change
and current verification evidence are available.

## 6. Specialist review, when required

Here the hypothetical project rule requires CLI compatibility review. A fresh
specialist `cli-01` examines `B..R1` independently of `review-01`. Help shows
the original accepted choices, option names and defaults are unchanged, and
both advertised choices work. The specialist records AC-1 pass; AC-2 and
INV-1 unverified for the missing checks. Verdict changes requested, Standard
risk unchanged. The specialist records finding S-1, a blocking evidence gap
in CLI rejection and default behavior, with the remedy to obtain current
results for those paths.

**Incomplete specialist review** — the general reviewer speaks for the
specialist or the specialist has only an implementation summary. Dispatch
the missing required independent assessment with the actual diff and evidence.
Where no specialist review is required by applicable risk or project rules,
omit this stage.

## 7. Fixes and renewed verification

A fresh fix worker receives the findings and `R1`. It produces commit `R2`
adding help-versus-parser and unsupported-choice regression tests and commit
`R3` exercising defaults in both supported configurations. The actual
`R1..R3` diff shows both commits, and the current self-review maps the renewed
checks to AC-1, AC-2 and INV-1. The fixes address F-1, F-2 and S-1 in scope,
with their final dispositions pending recheck.

A fresh verifier at `R3` reruns the planned checks and required project suite.
Both supported choices succeed; `yaml` is rejected; advertised and accepted
choices match; all valid defaults are supported. Each requirement has current
passing evidence and the report identifies the actual `R3` diff and check
output.

**Incomplete fix** — if only the rejection test at `R2` landed, F-2 and the
default portion of S-1 remain unresolved even if F-1 passes. Obtain the missing
default check and review its result before closing those blockers.

## 8. Recheck after multiple commits

Fresh reviewers reassess their respective prior scopes. The orchestrator
supplies both full prior reports, current requirements, `B`, `R1`, `R3`,
and current `R3` verification. For a scoped recheck, confirm the prior report
covered the same requirements, scope and base, the previous head is exactly
the reviewed `R1`, and `R1` is an ancestor of `R3`. With actual full SHAs
substituted for shell variables, inspect the comparison:

```sh
git merge-base --is-ancestor "$prior_head" "$current_head"
git diff "$base" "$current_head"
git diff "$prior_head" "$current_head"
```

The independent recheck records the exact endpoints `R1..R3`, confirmed
base `B`, unchanged requirements and scope, established ancestry, and
reason for recheck (both fixes descend from the verified prior review).
It inspects the entire intervening diff, affected parser/test context,
regression results and outstanding findings. Whole-change risk remains
Standard.

| ID | Result at R3 | Evidence |
| --- | --- | --- |
| AC-1 | Pass | R1 help diff unchanged, current R3 help check passes. |
| AC-2 | Pass | R2 test change in R1..R3 plus R3 results for advertised/accepted choices and unsupported choice rejection. |
| INV-1 | Pass | R3 test change and passing default checks in both configurations. |

F-1 and F-2 resolved by the corresponding current tests and diff. Independent
verdict approved. The specialist's own recheck of the same baseline,
comparison and relevant context confirms S-1 resolved, with all applicable
criteria passing, CLI compatibility preserved and its own approved verdict.
The combined recheck fixture summarizes these two separate reviewer reports.

**Incomplete recheck** — a comparison of only `R2..R3` would miss the first
fix. If the prior report or endpoints are stale or unverifiable, the base
changes, history is rewritten, requirements or scope change, or impact is
uncertain, request a fresh full base-to-current-head review. Keep that review
pending if the full diff is unavailable. An unresolved unrelated blocker
keeps its disposition open even when another finding is fixed.

## 9. Synthesis, when several reviewers are required

A fresh synthesis worker receives the independent and specialist recheck
reports and evidence for `R3`. It compares their scopes, evidence and
verdicts, records the passing AC/INV outcomes, all three resolved findings,
Standard risk, and an approved combined review outcome. The orchestrator
records both separate reports and the synthesis in the issue. The review
outcome remains separate from human approval.

**Incomplete synthesis** — an independent report is current but the
specialist report concerns `R1`. Keep the combined review pending until
the specialist supplies a valid current recheck or full review.
When the applicable rules require only one reviewer, synthesis is unnecessary.

## 10. Final risk, evidence and approval

The orchestrator examines the entire final `B..R3` diff. The supported
behavior, config, public option names and defaults are preserved. The
Standard risk and originally agreed review requirements remain applicable.
The record lists the current verified settings, mandatory checks, passing
criteria, reviewed revision, and resolved blockers with both reviews and
synthesis linked. Publication and merge authorization are separate human
decisions. PR #34 already exists as a draft opened with publication authority.
A fictional approval record would identify the designated human, PR #34, head
`R3` and merge authorization. In a real workflow the designated human must explicitly approve
the current reviewed revision for merge; no command shown here grants that
approval.

**Incomplete gate** — if a human approved `R1` before the fixes, that
approval cannot authorize merging `R3`. Keep merge pending for explicit
approval of the current reviewed revision and renew any other evidence
affected by later edits.

## 11. Publication and merge

The fictional publication worker, acting on explicit publication authority,
updates draft PR #34 against the default branch `main`. Its body links
issue #12 with `Closes #12`, check results, findings, dispositions and gaps.
The issue links back to the PR. The worker records the current head and
observes live GitHub-recognized closing references, for example:

```sh
gh repo view --json defaultBranchRef
gh pr view 34 --json baseRefName,headRefOid,closingIssuesReferences
```

For this illustration, the live default and PR base both equal `main`,
the head equals `R3`, and the recognized closing set is exactly issue #12.
The record would also require live CI results, completed required reviews,
and the designated human's explicit current-revision authorization before
merging through the established process. Those are hypothetical conditions,
with no real authorization represented here.

**Incomplete publication** — the recognized closing set contains #12 and
#13, or contains neither despite the PR body. Correct the PR with appropriate
authorization, recheck the live base and closing references, and keep merge
pending until the intended set and current base are confirmed (even if the
intended set is empty).

## 12. Confirm the post-merge outcome

Assuming a real human had explicitly approved the reviewed revision and
the intended PR had merged, the publication worker records merge commit `M`
and queries the intended issue's live status.

```sh
gh issue view 12 --json state
```

The fictional result is `CLOSED`; the worker records the observed outcome
against the merged PR #34 and issue #12. The orchestrator confirms completion.

**Incomplete closure** — if the issue remains open, or GitHub is unavailable,
report the specific open or unverifiable issue. Keep completion pending;
obtain the live closure evidence or arrange the required resolution.

## Optional structured examples

[The schema](handoff.schema.json) uses JSON Schema
[Draft 2020-12](https://json-schema.org/draft/2020-12). It describes compact
example handoffs with step statuses and assessments that may return a negative
verdict or unverified evidence. It covers
all twelve example stages, including optional specialist and synthesis
stages when required. [Complete shapes](complete.json) and
[missing-field counterexamples](incomplete.json) use the same illustrative
CLI lifecycle. They are optional teaching fixtures, with no runtime
representation, mandatory adopter tool or implication of actual approval.

Run the contributor-only fixture checks in a locked development environment.

```sh
uv run --locked python -m pytest tests/tooling/test_handoff_examples.py
```

The contributor lockfile selects `jsonschema` 4.26.0, whose
[validator documentation](https://python-jsonschema.readthedocs.io/en/v4.26.0/validate/)
describes Draft 2020-12 support and schema validation against its metaschema. Type stubs support the repository's
strict mypy checks. Using an established validator avoids maintaining a
partial implementation of the specification. The representation is
intentionally compact and non-normative. It requires meaningful fields and
nonempty values, and can catch omissions. It cannot verify execution
attestation, current tests, ancestry, correctness of evidence, real closing
references or human approval. Apply the existing workflow and
[acceptance-verification rubric](../../skills/verify-acceptance/SKILL.md)
to assess the actual evidence. See [qualitative comparison](assessment.md)
for realistic cases where a structurally complete handoff remains pending.

# Worked example assessment

The [acceptance-verification rubric](../../skills/verify-acceptance/SKILL.md)
requires traceability from user stories to criteria, revision-specific
evidence, and a separate pass, fail or unverified judgment for each
requirement. The existing planner, implementer and independent reviewer
roles in the [optional adapter](../../adapters/codex/README.md) can supply
the respective reports. The orchestrator still checks the gates.

This comparison uses the fictional CLI example's own requirements (US-1
maps to AC-1 and AC-2, with INV-1 applicable) and the checks described in the
[walkthrough](README.md). The qualitative judgments below are a worked
rubric application by the example author. They illustrate the judgments a
maintainer should make from the stated facts. They do not constitute an
actual human approval or a verified independent review of a real CLI diff.

## Missing required fields

Each counterexample in [incomplete.json](incomplete.json) omits one required
evidence field from the corresponding [complete shape](complete.json).
The contributor tests assert that every complete record validates and
every incomplete record produces the intended required-field error.

| Stage | Complete shape and qualitative judgment | Omitted field | Qualitative judgment of incomplete handoff |
| --- | --- | --- | --- |
| Dispatch | Scope, research instruction and verified execution settings supplied | verified_settings | Unverified execution; pending required dispatch. |
| Planning | Linked applicable guidance, US/check mapping and risk supplied | check_mapping | Unverified planned AC/INV coverage; return to planning. |
| Implementation | Blocked, with partial current results explicitly reported | actual_diff | Unverified change identity and scope. |
| Verification | Completed assessment, AC-1 pass and AC-2/INV-1 unverified | check_output | Claimed passes unverified without current check evidence. |
| Independent review | Full review at R1, changes requested with blocking findings | actual_diff | Cannot establish coverage of proposed change; pending. |
| Specialist review | Separate full review, changes requested with S-1 open | findings | Required findings and dispositions unverified. |
| Fix | Both fix commits and outstanding review dispositions supplied | findings | Resolution of blockers unverified. |
| Recheck | Same-scope baseline and ancestry established, all findings resolved under R3 | baseline_verification | Request full review, pending if full diff unavailable. |
| Synthesis | Current independent reports reconciled | inputs | Cannot establish required review inputs; pending. |
| Final gate | R3 evidence and fictional current-revision human decision recorded | human_decision | Approval unverified; merge pending. |
| Publication | Fictional publication record and matching live base and closure set | recognized_closures | Merge pending until recognized closure set is verified. |
| Post-merge | Fictional live closed state for intended issue | closure_confirmation | Completion pending until live closure verified. |

The rubric also recognizes the intentionally incomplete acceptance outcome
in the full R1 implementation, verification and review shapes. AC-2 and
INV-1 remain unverified until the fixes and current rechecks. A complete
report with a negative verdict is useful evidence and has a valid shape.

## Evidence present but inadequate

[Semantic-gap fixtures](semantic-gaps.json) contain the following reports.
Their required fields are present, so the schema accepts them. A qualitative
assessor examines their actual content.

| Case | Shape check | Rubric judgment and action |
| --- | --- | --- |
| Configuration-only settings | Pass | Unverified execution; verify actual settings or arrange required manual handoff. |
| Missing research instruction | Pass | Planning dispatch incomplete; add official research requirement and redispatch. |
| Unmapped criterion | Pass | AC-2 lacks a planned check; return to planning. |
| Stale verification | Pass | Claimed results unverified for R1; rerun current checks. |
| Missing actual diff | Pass | AC/INV results unverified; obtain full diff. |
| Stale review baseline | Pass | Baseline evidence reports B2 and unknown ancestry despite the claimed base B. The `R2..R3` diff also omits the first fix. Approval and resolved dispositions are unsupported; obtain a full `B2..R3` review. |
| Unrelated blocker | Pass | Open F-2 and S-1 contradict the INV-1 pass and approved verdict. Keep both blockers open and INV-1 unverified until current default checks and the specialist assessment support resolution. |
| Stale human approval | Pass | R1 approval cannot authorize R3; merge pending. |
| Unexpected closing issue | Pass | The recorded recognized set {12, 13} contradicts the check output claiming {12}. Closure-set readiness is unverified. Query live GitHub closing references, correct any mismatch with the intended set {12}, and recheck before merge. |
| Unverifiable closure | Pass | Issue state unverified; completion pending. |

A shape validator is suitable for catching omitted fields. The twelve
complete shapes pass and twelve missing-field shapes fail for this purpose.
There are no unexpected shape results in those examples. All ten semantic-gap
records pass structure while the rubric identifies required evidence or
readiness gaps. Interpreting a structural pass as readiness would therefore
produce ten false positives among those counterexamples. There are no observed
false negatives in the supplied complete shapes, including correctly recorded
blocked or negative assessments. This finite, authored fixture set gives no
estimate of accuracy on unseen handoffs. A real human's assessment and live
evidence cannot be obtained from the fictional records.

As follow-up, maintainers can compare independent reviewer judgments on new
examples, especially contradictory or stale evidence, add counterexamples for
recurring mistakes, and check a new fixture against the rubric before
tightening the schema. A project could also check criterion ID coverage
and compare recorded revision identifiers and issue sets mechanically, if
its actual handoff format warrants those checks. Git ancestry, host execution
attestation, the accuracy of results and human approvals still need the
applicable live evidence and independent judgment. The workflow remains
usable with ordinary Markdown handoffs and no validator.

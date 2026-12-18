# Add a concise skill catalog

[Issue #44](https://github.com/patrickmediodia/workflow-kit/issues/44)

Revision 1. The product owner approved the research direction and plan with
the `Description` header and brief descriptions before issue publication.
Use the issue's approved wording, one sentence per skill.

## Research

The current main branch contains `review-artifact` and `review-overview`.
Their respective `SKILL.md` files define how to use and defer each skill.
A single table next to those files provides one place to compare both and
open their authoritative instructions.

## User story

**US-001** As a Workflow Kit contributor, I want a short catalog beside the
skills so I can choose the appropriate skill and find its instructions without
reading both skill files first.

## Acceptance and verification

- **AC-001 · US-001** The sole product change is `skills/README.md` with a
  `# Skills` heading and one two-column Markdown table headed `Skill` and
  `Description`. Check the diff and table. Extra catalog content, skill
  READMEs or changes to skill behavior fail acceptance.
- **AC-002 · US-001** Link `review-artifact` and `review-overview` to
  their respective relative `SKILL.md` paths. Compare the rows with the
  current main branch's skill inventory and open each link. Missing or extra
  rows and broken links fail acceptance.
- **AC-003 · US-001** Use the approved one-sentence descriptions. Verify that
  the artifact description says to prepare or refresh `review.md` before the
  merge decision and wait when synthesis is unverified or inputs changed.
  Verify that the overview description introduces the ticket's motivation,
  changes and review focus while preserving assigned reports and approvals.

## Risk and delivery

Lightweight. The change improves navigation for contributors and preserves
behavior, compatibility and authority. Revert the README to roll back.
Publish the issue before implementation. Branch from current main, verify the
criteria and run all locked repository checks. Complete self-review and
independent final risk classification before presenting the reviewed change.
Open a pull request targeting main with the issue closure, checks and any
gaps. The designated human retains the separate merge decision.

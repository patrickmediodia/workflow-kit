# Apply proportional review to Workflow Kit host decisions

[Issue #21](https://github.com/patrickmediodia/workflow-kit/issues/21) · M2.5 ·
The product owner approved the researched direction and revision 1 in session
before issue publication. Merge requires a separate human decision.

## User stories

- **US-001** As a maintainer, I want review effort to match the impact of each change so that routine work stays quick and high-impact changes receive independent scrutiny.
- **US-002** As a project owner, I want to see what each review cost and why checks were repeated so that I can tune future reviews.

## Acceptance criteria

- [ ] **AC-001 · US-001** Each plan records impact, consumers, compatibility, reversibility, rationale, profile, checks, reviewers and human gates. The host applies the highest matching default below. Investigate unknowns before routing and reassess changed scope before proceeding.

| Profile | Change | Minimum beyond universal requirements |
| --- | --- | --- |
| Lightweight | Reversible, non-operational | Targeted checks and self-review |
| Standard | Bounded, compatible | Relevant tests and one fresh independent reviewer |
| Elevated | Breaking, operational or changes authority | Full suite, three-person council, applicable specialists and synthesis. Assess migration and rollback |
| Critical | Irreversible or severe impact | Elevated route with specialist review, explicit human gates before action and independent verification |

- [ ] **AC-002 · US-001** Preserve self-review, mandatory checks, role assignments and human approvals. Stronger explicit requirements prevail. Use the handoff or single report for simpler routes and retain verified synthesis wherever prepare-review is required. Both roadmap edits qualify as Lightweight, yet #10 required a council and #19 used self-review. Missing approvals, failed checks or stale required evidence block progress.
- [ ] **AC-003 · US-001, US-002** Reuse passing evidence tied to unchanged inputs. Record why a rerun is needed, including changed inputs, disputed results or required independent verification. Keep prior attempts.
- [ ] **AC-004 · US-002** Existing handoffs record review attempts, elapsed time and reported token usage and cost. Mark missing values unavailable. Never estimate them.

## Tasks and verification

1. **TASK-001 · AC-001–002** Point AGENTS.md to active defaults in docs/workflow.md. Walk through #10, #19, an optional field, a breaking removal, an irreversible migration, unknown compatibility and scope escalation. Test missing approvals and failed checks.
2. **TASK-002 · AC-003–004** Add compact evidence guidance to docs/workflow.md. Check reuse, stale evidence, retries and partial reporting. Update only M2.5 status and next milestone wording in docs/roadmap.md.
3. **TASK-003 · All** Check links, anchors, diff scope and `git diff --check`. Run locked Ruff format check, Ruff lint, strict mypy and pytest. Preserve required CI. Limit other edits to the new `tickets/<number>-proportional-review/` plan.md, implement/attempt/<N>/summary.json, review/attempt/<N>/{brief,council-a,council-b,council-c,governance,synthesis}.json and review.md. Leave the engine, CI, examples, skills and historical evidence unchanged.

## Review for this change

**Elevated.** The instructions change review authority for hosts and
contributors. The change is compatible with existing CLI and configuration
consumers. Reverting the guidance restores prior practice. Use the existing
process on a frozen revision with three fresh reviewers, a separate specialist
checking approval boundaries, independent synthesis and a human review brief.
Require current approval from each council reviewer and the specialist, plus
separate human merge approval. The approved path ends at the repository merge.

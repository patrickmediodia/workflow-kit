The design lives in prior conversations. Contributors need a reliable starting point in a fresh clone.

## Risk assessment

Low risk, documentation only. Use the lightweight profile. Examples could imply that the CLI is available. Label proposed behavior and distinguish it from manual work.

## Research

Build our own engine for learning and project-specific handoffs.

- [OpenSpec](https://openspec.dev/docs/schemas/schema-yaml) — Declare dependencies so independent steps can proceed in any order.
- [Agent Skills](https://agentskills.io/specification) — Use portable skill descriptions and load instructions on demand.
- [DORA](https://dora.dev/capabilities/streamlining-change-approval/) — Scale review effort to the risk of a change.

## User stories

- **US-001** As a contributor, I want to discover the design from a fresh clone so that I can contribute without prior conversations.
- **US-002** As a workflow coordinator, I want to delegate each stage or step with focused context so that workers can resume and review work independently.
- **US-003** As a maintainer, I want to distinguish agreed decisions from open proposals so that I can review implementation choices.

## Acceptance criteria

- [ ] **AC-001** README.md and AGENTS.md direct readers to relevant documents and explain that the CLI is planned.
- [ ] **AC-002** Explain YAML definitions, separate JSON artifacts, Markdown rendering, ownership, vendoring and skill resolution. Trace one example across all three formats.
- [ ] **AC-003** Document the main session’s coordination role, separate worker sessions, handoff inputs and outputs, human gates and independent review. If isolated review is unavailable, it remains pending.
- [ ] **AC-004** Show how risk profiles change required steps. Cover missing skills, invalid dependencies, stale reviews, failed checks and escalation after maxAttempts.
- [ ] **AC-005** Identify open decisions, verify local links, parse structured examples and record verification results.

## Implementation details

1. Write short entry points and a design overview. (AC-001, AC-002)
2. Document stage and step orchestration, reviews and risk profiles. (AC-003, AC-004)
3. Use this documentation ticket to demonstrate manual Plan and Implement handoffs. Preserve separate artifacts and record only actual decisions. (AC-002, AC-003)
4. Have an independent reviewer check each criterion and summarize evidence in the linked pull request. (AC-001, AC-002, AC-003, AC-004, AC-005)

This change excludes CLI implementation, executable schemas, releases and deployment.

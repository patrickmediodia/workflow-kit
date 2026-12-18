# Version the worker role assignments for Workflow Kit

[Issue #9](https://github.com/patrickmediodia/workflow-kit/issues/9) · Revision 2 approved by the product owner.

## Scope and research

Use [AGENTS.md](../../AGENTS.md) as the authority for role assignments on
Workflow Kit. Keep OpenAI as the default and add an explicitly selected
Claude option. The [design](../../docs/design.md) keeps agent execution
outside the reusable engine. The [development workflow](../../docs/workflow.md)
defines separate workers and designated human approval.

The Claude API reference lists the Opus 5.5 and Sonnet 5.5 model IDs. Claude Code
documents model and effort selection, which can be affected by host overrides
and fallback. Check the effective settings before accepting a dispatch as
verified. [Claude model IDs](https://platform.claude.com/docs/en/models/overview) · [Claude Code subagents](https://code.claude.com/docs/en/sub-agents)

## User stories

- **US-001** As a Workflow Kit maintainer, I want consistent worker assignments across clones for the selected provider so that each session can dispatch workers without relying on personal memory.

## Acceptance criteria

- [ ] **AC-001 · US-001** A fresh clone exposes all six role assignments in `AGENTS.md`. OpenAI remains the default and retains its current assignments. Claude requires explicit selection.

  | Role | OpenAI model | Claude model | Reasoning effort |
  | --- | --- | --- | --- |
  | Planning | `gpt-6.3-astra` | `claude-opus-5-5` | medium |
  | Implementation | `gpt-6.2-sol` | `claude-sonnet-5-5` | medium |
  | Independent and specialist review | `gpt-6.2-sol` | `claude-sonnet-5-5` | high |
  | Synthesis | `gpt-6.3-astra` | `claude-opus-5-5` | medium |
  | Review artifact | `gpt-6.2-sol` | `claude-sonnet-5-5` | medium |
  | GitHub publication | `gpt-6.2-sol` | `claude-sonnet-5-5` | low |

- [ ] **AC-002 · US-001** The orchestrator uses separate worker sessions, keeps each council attempt on one provider, assigns synthesis to a separate worker, and leaves approval authority with designated humans.
- [ ] **AC-003 · US-001** If the host cannot select or verify the chosen provider, model, or effort, the orchestrator reports the gap. The step stays pending until a verified separate handoff or a documented human exception. The orchestrator reports only verified dispatch settings and makes no silent provider or model substitutions.
- [ ] **AC-004 · US-001** The assignments apply to Workflow Kit contributor guidance. Runtime provider profiles and role assignment support are deferred to M5. The reusable workflow engine and CLI stay host and provider agnostic.

## Risk and compatibility

An incorrect default or automatic fallback can change who performs the work
without the maintainer's knowledge. Check both provider columns and verify
effective settings. OpenAI settings carry forward from revision 1. The
change needs no consumer migration or deployment. Use the standard
three-reviewer council and separate synthesis. No specialist review is needed.

## Implementation and verification

- **TASK-001** Add the Claude model column and document the provider selection default in `AGENTS.md`. (AC-001, AC-004)
- **TASK-002** Document separate worker sessions, a single provider per council attempt, separate synthesis, human approval and unsupported settings. (AC-002, AC-003)
- **TASK-003** Check both model columns in a clean checkout, walk through supported and unsupported dispatch, inspect the diff, and freeze the revision for council attempt 2. (AC-001, AC-002, AC-003, AC-004)

Revision 2 supersedes the inputs reviewed in attempt 1. Its [synthesis](review/attempt/1/synthesis.json)
and [human brief](review.md) record the earlier revision. Attempt 2 must
review the new frozen revision before a current brief, publication update
and separate human merge approval.

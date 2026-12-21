# Optional Codex adapter

These project-scoped role examples supplement the shared [workflow guidance][workflow]
on Codex hosts that support custom subagents. You can use the core workflow
without any of them. Keep the consumer project's rules, model choices, host
controls and human approval requirements in force.

## Adopt the roles you need

Start with one role or select any combination.

| Role | Assigned step |
| --- | --- |
| [planner](agents/planner.toml) | Research and planning |
| [implementer](agents/implementer.toml) | Implementation and self-review |
| [reviewer](agents/reviewer.toml) | Independent general review |

1. Follow the kit's [setup instructions](../../docs/SETUP.md) for the core
   guidance, including the [result schema](../../schemas/handoff.schema.json)
   and [example replies](../../examples/handoffs/) at their original paths
   in the project root. Obtain the adapter
   from the same source revision in a separate directory. Record its commit SHA
   and the selected files in your project's
   work record, together with any local changes you make to them.
2. Inspect the project's `.codex/config.toml`, project and personal agent
   directories (`.codex/agents/` and `~/.codex/agents/`) and existing dispatch
   guidance. Check both filenames and each role's `name` field. If a selected
   name conflicts with another role or a built-in agent, keep the existing role
   or give the new role a unique name, updating its filename, `name` field and
   dispatch guidance together. Avoid relying on discovery order to resolve
   duplicates.
3. Copy only the selected role TOML files into the project's `.codex/agents/`
   directory. Each is a standalone definition, so no registration or project
   configuration change is required for hosts supporting this format.
4. If you want to change additional subagent defaults, use
   [config.example.toml](config.example.toml) as a reference. Merge only chosen
   settings into the existing `[agents]` table of `.codex/config.toml` (or
   create the table if needed). Add missing keys or reconcile existing ones by
   hand. Preserve unrelated settings and existing limits, permissions, approval
   and managed policies. The example is commented out and has no active values.
5. Review the diff and check the setup below in a fresh trusted project session.
   The project must already be approved for trust by its maintainer. Codex
   skips project-local configuration in untrusted projects. Do not change trust
   to make the adapter load. Commit selected changes through the project's
   established process.

## Dispatch

The orchestrator defines parent deliverables and child tasks in the work record
and assigns one fresh worker per eligible step. Request a selected role by its
configured `name`. Record the complete assignment context and bind its UUID4
to the trusted worker session before dispatch. Give the worker a concise brief
naming the assigned role procedure and required reading from the workflow
index, using the [dispatch template](../../templates/dispatch.md) or equivalent
instructions, and request one result under the
[worker result schema](../../schemas/handoff.schema.json). Use the
[handoff](../../templates/handoff.md) or [review](../../templates/review.md)
template for guidance and examples. The host retrieves
assignment context and settings from its record and trusted session metadata.
For detached manual exchanges, carry the assignment UUID in the envelope and
verify the sender. Resolve replies to the current attempt, validate the raw
JSON result and render its summary using the shared host helper. Independently
inspect evidence before acceptance in both reporting modes. Include the
shared planning research instruction in every planning dispatch, even when
separate research is available. Follow
[planning guidance](../../docs/workflow/planning.md) and scale research to the task. A separate
researcher is optional.

If a role is missing or incompatible, use a fresh general-purpose worker
with the same explicit instructions if the consumer's rules permit it. Use
fresh workers for other steps, including verification, specialist reviews,
fixes, rechecks and synthesis. Follow the shared workflow's publication rules
and approvals. If a required named worker cannot be used and substitution is
prohibited, or subagents are unavailable, arrange separate manual worker
handoffs or keep the step pending. Report the gap and evidence to the
orchestrator. Never reuse a worker from another step to fill a missing role.

Roles describe responsibilities. Host controls and the shared workflow govern
authority. The planner and reviewer are instructed to avoid edits, but those
instructions do not create a separate read-only sandbox.

## Model and reasoning defaults

No shipped role sets `model` or `model_reasoning_effort`. Codex resolves these
from the spawn request, then `[agents]` defaults, then the parent settings.
When a model comes from a spawn request or an `[agents]` default and neither
supplies an effort, Codex uses the selected model's default effort. An
explicit setting in a custom agent file takes priority over the resolved
value. For an example of optional local pins, add both fields to your selected
role's copy as top-level TOML keys.

| Role | `model` | `model_reasoning_effort` |
| --- | --- | --- |
| planner | `"gpt-6.3-astra"` | `"high"` |
| implementer | `"gpt-6.2-sol"` | `"high"` |
| reviewer | `"gpt-6.3-astra"` | `"high"` |

For a local `planner.toml`, the two additional keys would look like this.

```toml
model = "gpt-6.3-astra"
model_reasoning_effort = "high"
```

These optional pins are best-effort preferences and depend on model, client,
account and reasoning-effort availability. If a pin is unavailable or prevents
dispatch, choose another permitted setting or remove the pin to inherit the
existing settings. The orchestrator records verified provider, model and
reasoning effort, with one outcome (Preferred for a verified preferred
assignment, Fallback for a verified alternative or Unverified when actual
settings cannot be verified). Use trusted dispatch or session evidence.
Settings alone do not block a step or require further verification, manual
handoff or human approval. Keep applicable project and host restrictions and
review council provider requirements in force.

CLI overrides, trusted project config, profiles, user settings and host
defaults determine the general configuration in descending order of
precedence. Managed requirements continue to constrain available settings.
See the official [Codex config basics][config] and [subagent
documentation][subagents] for your version, including the inheritance rules
and supported keys.

## Check adoption

Record the CLI or host version and inspect these cases in disposable projects
using the same configuration format and permissions as the intended host.

- Begin with no adapter roles, then one and finally multiple selected roles.
  Confirm the expected names are discovered and unselected names are absent.
- Repeat with existing project settings and local/global roles. Compare
  before-and-after configuration and tracked files, including permission and
  approval settings. Exercise inheritance with no pins and any chosen pins,
  including a conflicting spawn/default choice.
- Test a conflicting name, a missing role and an unavailable model. Resolve
  collisions and follow the dispatch fallback rules above, using the settings
  outcome recorded by the orchestrator.
- Compare approved trusted and untrusted test projects, confirming the project
  configuration and local roles are skipped in the untrusted case. Preserve
  production trust settings.

For Codex CLI versions that support the debug command, `codex --version` and
`codex debug prompt-input 'List available worker roles'` let you inspect the
rendered local prompt context without spawning a worker. Look for the custom
roles and any explicit role settings. Check config parsing and inherited
defaults against the applicable config layers, and keep diagnostic output
local since it can contain project and user context. Local discovery and
configuration evidence establishes only what the host has loaded. Use a
fresh authorized live session and a small handoff to check execution and
worker behavior. Record the settings outcome using available evidence.
Record other results, failures and unverified evidence in the work record, and
keep required workflow steps pending until any blocking gap is resolved.

## Update or roll back

Compare the recorded source revision with the new revision, then merge changes
only into adopted role files and chosen config keys, keeping local names,
pins and instructions. Reconcile dispatch guidance if needed. Review the diff,
repeat checks and record the updated revision and local adaptations. To roll
back, restore the prior versions of changed files and settings, and remove
only roles or keys added by this adoption. Preserve subsequent unrelated
changes, remove adapter-specific dispatch instructions and recheck the previous
workflow. Follow the project's review and publication process for both updates
and rollback.

[workflow]: ../../docs/workflow.md
[config]: https://developers.openai.com/codex/config-basic
[subagents]: https://developers.openai.com/codex/subagents

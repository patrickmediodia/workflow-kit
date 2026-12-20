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
   guidance. Obtain the adapter at a chosen source revision in a separate
   directory. Record its commit SHA and the selected files in your project's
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

The orchestrator assigns one fresh worker per workflow step. Request a selected
role by its configured `name`, supply the task and constraints using the
[dispatch template](../../templates/dispatch.md) or equivalent instructions,
and request the [handoff](../../templates/handoff.md) or
[review](../../templates/review.md) appropriate to the step. Include the shared
planning research instructions in every planning dispatch, including revised
proposals and when separate research is available. A separate researcher is
optional. Use the shared planning traceability and review baseline gates.

Read the project's role guidance, applicable named role TOML and relevant
recorded decisions before asking about settings. Resolve intended settings
from the applicable configuration layers below and the allowed dispatch
choices. Reuse settled choices within their recorded scope. Preserve project
and host requirements and ask only about unresolved human decisions.

If a role or required setting is missing, conflicting or incompatible, use a
fresh general-purpose worker with the same explicit instructions if the
consumer's rules permit that substitution. Use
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
value. A role that pins only `model` retains the effort resolved before the
role file is applied. Confirm that the effort is supported by that model.
Custom role files inherit the parent's provider and permissions. For an example
of optional local pins, add both fields to your selected role's copy as top-level
TOML keys.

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

These pins are optional examples and depend on model, client, account and
reasoning-effort availability. Check the host's model picker or model catalog.
On supporting CLI versions, `codex debug models --bundled` lists the models
and reasoning efforts known to that binary. The bundled catalog cannot establish
account access. Confirm live availability with an authorized small worker task
using the intended role and settings before relying on a pin. If unavailable,
report the failed or unverified assignment and seek an allowed model choice or
remove the pin to inherit the existing settings.

CLI overrides, trusted project config (nearest directory wins), profiles,
user settings, managed defaults, system config and built-in defaults determine
general configuration in descending order of precedence. Enforced managed
requirements continue to constrain available settings.
See the official [Codex config basics][config] and [subagent
documentation][subagents] for your version, including the inheritance rules
and supported keys.

Record the requested or configured provider, model and effort with sources and
scope (such as the parent session, role file or spawn request). Independently
verify actual settings using host execution metadata or another reliable
attestation for that particular worker and step. Record each actual setting
and its source and scope in the handoff. Role discovery, parsed configuration
and model availability establish intended settings and capabilities only.
When execution attestation is missing or conflicts, report the affected
settings as unverified. Arrange a permitted separate manual handoff or keep
the required dispatch pending when a required setting or its verification
cannot be established.

## Check adoption

Record the CLI or host version and inspect these cases in disposable projects
using the same configuration format and permissions as the intended host.

- Begin with no adapter roles, then one and finally multiple selected roles.
  Confirm the expected names are discovered and unselected names are absent.
- Repeat with existing project settings and local/global roles. Compare
  before-and-after configuration and tracked files, including permission and
  approval settings. Check the resolved model and effort with no pins and
  with any chosen pins, including a conflicting spawn/default choice.
- Test a conflicting name, a missing role and an unavailable model. Resolve
  collisions and follow the dispatch fallback rules above. Record a model
  availability gap even if the role is discoverable.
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
fresh authorized live session and verify a small handoff to check execution,
inherited model settings, availability and worker behavior.
Record results, failures and unverified evidence in the work record, and keep
required workflow steps pending until any blocking gap is resolved.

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

[workflow]: ../../AGENTS.md
[config]: https://developers.openai.com/codex/config-basic
[subagents]: https://developers.openai.com/codex/subagents

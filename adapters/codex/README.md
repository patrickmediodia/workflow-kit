# Optional Codex adapter

These project-scoped role examples supplement the shared [workflow guidance][workflow]
on Codex hosts that support custom subagents. You can use the core workflow
without any of them. Keep the consumer project's rules, model choices, host
controls and human approval requirements in force.

## Optional GitHub read permissions

Workflow Kit includes project-scoped rules for routine GitHub CLI read
commands. They are independent of the role adapter. Trusted Workflow Kit
checkouts on supported Codex hosts may load them automatically. Confirm the
host requirements in the setup guide before activating the rules or
restarting Codex. Consumer projects can adopt them with
`--codex-github-reads` or by copying the reviewed policy file.
Review the permitted commands, cross-repository scope, host protections,
installation, verification and rollback in the
[setup guide](../../docs/SETUP.md#optional-codex-github-read-permissions).

## Optional scoped Git and GitHub operations

For supported hosts, an administrator can separately adopt the scoped helper
for one approved repository, issue and worktree. Follow the
[host requirements, setup and verification](../../docs/SETUP.md#optional-scoped-git-and-github-operations).
Keep the ordinary approval route when the host cannot verify this scope.

## Adopt the roles you need

Copy one or more selected roles into a project, or optionally link all eight
roles in a local Workflow Kit checkout.

| Role | Assigned step |
| --- | --- |
| [planner](agents/planner.toml) | Research and planning |
| [implementer](agents/implementer.toml) | Implementation, fixes and self-review |
| [verifier](agents/verifier.toml) | Verification and rechecks |
| [reviewer](agents/reviewer.toml) | Independent general review |
| [synthesizer](agents/synthesizer.toml) | Review synthesis and dispositions |
| [classifier](agents/classifier.toml) | Risk assessment and reassessment |
| [artifact-writer](agents/artifact-writer.toml) | Documentation and work record preparation |
| [publisher](agents/publisher.toml) | Authorized publication |

### Copy selected roles

1. Follow the kit's [setup instructions](../../docs/SETUP.md) for the core
   guidance. Obtain the adapter from the same source revision in a separate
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
   directory. If switching from the local symlink below, remove it first
   using [Update or roll back](#update-or-roll-back). Each role is a standalone
   definition, so no registration or project configuration change is required
   for hosts supporting this format.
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

### Link all roles locally in Workflow Kit

Use this option on Linux or macOS with symlink support when working in a local
Workflow Kit checkout. The link uses the eight definitions directly from the
adapter in that checkout, so there is no need to copy or register them. Work
from the Workflow Kit root in an already-trusted project.

1. Check the project and personal agent directories, configuration, dispatch
   guidance and role names as described under
   [Copy selected roles](#copy-selected-roles).
   This option requires all eight names to be available. Ensure `.codex` is
   either absent or a real directory and `.codex/agents` does not exist,
   including as a dangling symlink. If these requirements are unmet, keep
   existing files and use the copy option as appropriate. In a Git checkout,
   check `git ls-files -- .codex` and stop if `.codex` itself or any path at or
   under `.codex/agents` is tracked. Record whether `.codex` already exists.
2. In a Git checkout, find the local exclude file and open it in an editor.

   ```sh
   git rev-parse --git-path info/exclude
   ```

   Add the following line if it is absent, preserving all existing entries.

   ```gitignore
   /.codex/agents
   ```

   Git shares this file between linked worktrees of the same repository.
   Record whether you added the entry, so it can be removed when no worktree
   needs it. Keep the exclusion local.
3. From the Workflow Kit root, create the relative directory symlink.

   ```sh
   (
     if [ -L .codex ] || [ -e .codex/agents ] || [ -L .codex/agents ]; then
       printf '%s\n' 'Existing .codex symlink or .codex/agents path. Stop.' >&2
       exit 1
     fi
     if [ ! -d adapters/codex/agents ]; then
       printf '%s\n' 'Run from the Workflow Kit root with the adapter present.' >&2
       exit 1
     fi
     mkdir -p .codex && ln -s ../adapters/codex/agents .codex/agents
   )
   ```

   Check `readlink .codex/agents` reports `../adapters/codex/agents` and the
   eight role files are accessible through the link. In a Git checkout,
   `git check-ignore -v .codex/agents` must confirm the local exclusion,
   `git ls-files -- .codex/agents` must be empty, and
   `git status --short -- .codex` should show no changes from this setup.
   Resolve any discrepancies before proceeding. Record the source revision.
4. Follow [Check adoption](#check-adoption) in a fresh session with the
   project's existing trust approval. Confirm the eight configured names and
   settings are loaded and verify a named worker through an authorized live
   dispatch. Keep the symlink untracked and leave the shared role definitions,
   project configuration and trust settings intact.

## Dispatch

Follow the [delegation procedure](../../docs/workflow/delegation.md) and
request each selected role by its configured `name`. Use the
[dispatch template](../../templates/dispatch.md) or a direct brief. Every
planning dispatch includes the explicit research instruction from
[planning](../../docs/workflow/planning.md#research).

Use a fresh general-purpose worker with the same role instructions when a
custom role is missing or incompatible and project rules allow substitution.
Otherwise follow the [worker unavailability route](../../docs/workflow/delegation.md#worker-unavailability).
Role instructions describe responsibilities; host permissions govern access.

## Model and reasoning defaults

Each shipped role defines its preferred `model` and `model_reasoning_effort`
as top-level TOML keys. These preferences are maintained in the named role
files linked above. An explicit setting in a custom agent file takes priority
over the settings resolved from the spawn request, `[agents]` defaults and
parent settings. When a model comes from a spawn request or an `[agents]`
default and neither supplies an effort, Codex uses the selected model's
default effort.

Adapt these preferences in local copies for the models supported by your host.
When using the local symlink, changes through it affect the source role files.
Remove the local link before switching to the copy option for local edits.
If a pin prevents dispatch, choose a permitted setting or remove the pin to
inherit existing settings. Follow the
[worker settings procedure](../../docs/workflow/delegation.md#worker-settings).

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

For copied roles, compare the recorded source revision with the new revision,
then merge changes only into adopted role files and chosen config keys, keeping
local names, pins and instructions. Reconcile dispatch guidance if needed.
Review the diff, repeat checks and record the updated revision and local
adaptations. To roll back, restore the prior versions of changed files and
settings, and remove only roles or keys added by this adoption. Preserve subsequent unrelated
changes, remove adapter-specific dispatch instructions and recheck the previous
workflow. Follow the project's review and publication process for both updates
and rollback.

The local symlink follows the source revision of its own checkout. Recheck
adoption after updating that checkout. To remove the local link, first confirm
that `.codex` is still a real directory and that the symlink is the one added
by this setup. From the Workflow Kit root, run:

```sh
if [ ! -L .codex ] && [ -L .codex/agents ] &&
  [ "$(readlink .codex/agents)" = ../adapters/codex/agents ]; then
  rm .codex/agents
fi
```

Remove `.codex` with `rmdir .codex` only if this setup created it and it is
empty. In a Git checkout, remove the exact `/.codex/agents` entry from the
local exclude file only if this setup added it and no other worktree still
needs it. Leave other entries, existing roles and configuration intact.
Recheck the previous setup in a fresh session.

[workflow]: ../../docs/workflow.md
[config]: https://developers.openai.com/codex/config-basic
[subagents]: https://developers.openai.com/codex/subagents

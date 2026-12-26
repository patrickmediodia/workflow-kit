# Codex roles

[Install the roles](../README.md#install-roles) with `--host codex`. They go in
`.codex/agents/`. This page covers what is specific to Codex. See
[worker roles](../README.md) for the role list, customization and dispatch.

## Check the roles

Codex loads project `.codex/` settings [only in trusted projects][config].
Follow your maintainer's trust decision. Do not trust a project only to make the
roles load.

1. From the project root, print what Codex would load. This does not start a
   worker.

   ```sh
   codex debug prompt-input 'List available worker roles'
   ```

   Look for the [kit roles](../README.md#roles). If they are missing, check
   whether the project is trusted and whether you need to
   [create them](../../docs/setup/README.md#set-up-a-cloned-project). Keep the output
   private, because it can contain project and personal context.
2. In a new session, ask Codex to give one small authorized task to a role by
   name. Use `/subagents` in the CLI to follow it.

Record the Codex version, results and any gaps in the work record.

## Name conflicts

Installation stops if another project role, or an entry in the project's
`.codex/config.toml`, already uses a kit role name. See
[conflicts and limits](../../docs/setup/manager.md#role-conflicts). Check
personal roles in `~/.codex/agents/` yourself.

```sh
grep -rsE '^name *=' ~/.codex/agents
```

No output means that no names were found. A custom role with the name of a
[built-in agent][subagents] replaces it. No kit role uses a built-in name.

## Dispatch a role

Start the role without your conversation history. If your version offers
`fork_turns`, set it to `none`. Leaving it out can copy the whole conversation
and reject the role's settings.

## Models and effort

Each role sets `model` and `model_reasoning_effort`. These
[take precedence][subagents] over the values in a spawn request and over
`[agents]` defaults. To use others,
[make your own role](../README.md#use-a-different-model-or-instructions).
Follow the [worker settings procedure](../../workflow/delegation.md#worker-settings)
to record what was used.

Roles need no entry in `.codex/config.toml`. For optional subagent settings,
such as the number of concurrent workers, merge what you need from
[config.example.toml](config.example.toml) by hand.

## Skills and local files

The kit's skills go in `.agents/skills/`.
[Install a skill](../../docs/setup/integrations.md#install-and-invoke-skills)
to use it. With
[`--local`](../../docs/setup/README.md#keep-host-files-out-of-git), the manager
installs the skills. Codex's default sandbox blocks the fetch at session start,
so run `workflow-kit roles --apply` in your own terminal, then restart Codex.
See [local host files](../../docs/setup/manager.md#local-host-files).

## Optional permissions

Roles do not change permissions. The separate
[GitHub read permissions](../../scripts/permissions/github-reads.md) setting adds
a rules file under `.codex/rules/`. See also the
[scoped Git and GitHub helper](../../scripts/permissions/README.md).

[config]: https://learn.chatgpt.com/docs/config-file/config-basic
[subagents]: https://learn.chatgpt.com/docs/agent-configuration/subagents

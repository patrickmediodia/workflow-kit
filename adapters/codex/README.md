# Codex roles

Check and use the [worker roles](../README.md) in Codex. The roles go in
`.codex/agents/`.

[Install the roles](../README.md#install-roles) with `--host codex`.

## Check the roles

Codex loads project `.codex/` settings [only in trusted projects][config].
Follow your maintainer's trust decision. Do not trust a project only to make the
roles load.

1. From the project root, print what Codex would load. This does not start a
   worker. Keep the output private, because it can contain project and personal
   context.

   ```sh
   codex debug prompt-input 'List available worker roles'
   ```

2. Look for the [kit roles](../README.md#roles). If they are missing, check
   whether the project is trusted and whether you need to
   [create them](../../docs/setup/README.md#set-up-a-cloned-project).
3. In a new session, ask Codex to give one small authorized task to a role by
   name. Use `/subagents` in the CLI to follow it.
4. Record the Codex version, results and any gaps in the work record.

## Name conflicts

Installation stops if another project role, or an entry in the project's
`.codex/config.toml`, already uses a kit role name. See
[conflicts and limits](../../docs/setup/manager.md#role-conflicts). Installation
does not check personal roles. This command lists their names, so compare them
with the kit roles. No output means that no names were found.

```sh
grep -rsE '^name *=' ~/.codex/agents
```

A custom role with the name of a [built-in agent][subagents] replaces it. No kit
role uses a built-in name.

## Dispatch a role

Start the role without your conversation history. If Codex's spawn request
offers `fork_turns`, set it to `none`. Leaving it out can copy the whole
conversation, which makes Codex reject the role's settings.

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

## Skills

[Install a skill](../../docs/setup/integrations.md#install-and-invoke-skills)
to use it.

With `--local`, run `workflow-kit roles --apply` in your own terminal, then
restart Codex ([why](../../docs/setup/manager.md#prompts-and-restarts)).

## Optional permissions

Roles do not change permissions. For fewer permission prompts, see these
separate options:

- [GitHub read permissions](../../scripts/permissions/github-reads.md)
- the [scoped Git and GitHub helper](../../scripts/permissions/README.md)

[config]: https://learn.chatgpt.com/docs/config-file/config-basic
[subagents]: https://learn.chatgpt.com/docs/agent-configuration/subagents

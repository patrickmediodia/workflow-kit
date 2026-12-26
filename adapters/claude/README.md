# Claude Code roles

[Install the roles](../README.md#install-roles) with `--host claude`. They go in
`.claude/agents/`. This page covers what is specific to Claude Code. See
[worker roles](../README.md) for the role list, customization and dispatch.

Use Claude Code 2.1.354 or later, which the roles' pinned models
[require][models]. Check with `claude --version` and upgrade with
`claude update`.

## Load the workflow

The manager installs `.claude/rules/workflow-kit.md`, which points Claude Code
to `.workflow-kit/AGENTS.md`. Claude Code [loads it][rules] at session start,
with or without a `CLAUDE.md`.

With [`--local`](../../docs/setup/README.md#keep-host-files-out-of-git), there is
no rule file. Claude Code reaches the workflow only through `AGENTS.md`, so
[load it](#load-agentsmd).

## Load AGENTS.md

Your own instructions are in `AGENTS.md`. By default, Claude Code
[reads it directly][agents-md] only when there is no `CLAUDE.md`,
`.claude/CLAUDE.md` or `CLAUDE.local.md` in the working directory or above.
Your personal `~/.claude/CLAUDE.md` does not count.

If the project has one of those files, add this line to the `CLAUDE.md` beside
`AGENTS.md`. Create the file if needed.

```markdown
@AGENTS.md
```

The manager never edits `CLAUDE.md`. It prints a note if the import seems to be
missing, but checks only the files in the project root. Run `/memory` in a
session to confirm that `AGENTS.md` is listed. If it is missing, also add the
import.

## Optional permissions

Roles do not change permissions. The separate
[GitHub read permissions](../../scripts/permissions/github-reads.md) setting adds
a hook that allows listed reads, loaded by a plugin folder in `.claude/skills/`.
It leaves your settings unchanged.

## Check the roles

1. Check that the role files parse.

   ```sh
   claude plugin validate .claude/agents
   ```

2. In a session at the project root, type `@` and look for the
   [kit roles](../README.md#roles). Restart Claude Code if they do not appear
   within a few seconds. If the files are missing,
   [create them](../../docs/setup/README.md#set-up-a-cloned-project).
3. Dispatch one small authorized task to a role by name. While it runs, use
   `/tasks` to see its model and effort.

Record the Claude Code version, results and any gaps in the work record.

## Name conflicts

Claude Code identifies a role only by the `name` in its file, whatever the
filename or subfolder. Installation stops if another role in the project's
`.claude/agents/` already uses a kit role name. See
[conflicts and limits](../../docs/setup/manager.md#role-conflicts).

- Run `/doctor` to find [duplicates][scope] that the installer missed in the
  same folder.
- Check other locations yourself. A `.claude/agents/` folder nearer your working
  directory, your organization's managed agents and the `--agents` flag
  [override project roles][scope]. Project roles override personal ones.

  ```sh
  grep -rsE --include='*.md' '^name:' ~/.claude/agents
  ```

  No output means that no names were found.

## Dispatch a role

Dispatch the role by name, which starts it without your conversation history.
Do not use a fork, which inherits it. Do not set `omitClaudeMd`, because it
also removes the project's local rules.

## Models and effort

Each role pins a full model ID and an effort level, so it does not change when
an alias such as `opus` moves to a newer model.

- **One dispatch.** Ask for another model or effort when you dispatch the role.
- **Every dispatch.**
  [Make your own role](../README.md#use-a-different-model-or-instructions). Its
  `model` can be a full ID, an alias or `inherit`.
- **Cloud providers.** If your provider uses different IDs, map the pinned ones
  with [`modelOverrides`][overrides] in your Claude Code settings.

The `CLAUDE_CODE_EFFORT_LEVEL` environment variable [overrides][effort] every
role's effort. If your organization blocks a pinned model, Claude Code
[substitutes another][blocked-model]. Follow the
[worker settings procedure](../../workflow/delegation.md#worker-settings)
to record what was used.

## Skills

The kit's skills are separate from the roles and go in `.claude/skills/`.
[Install a skill](../../docs/setup/integrations.md#install-and-invoke-skills)
to use it. With `--local`, the manager installs them, and a session fetches them
after a prompt for the command. See
[local host files](../../docs/setup/manager.md#local-host-files).

[agents-md]: https://code.claude.com/docs/en/memory#agents-md
[blocked-model]: https://code.claude.com/docs/en/sub-agents#when-an-allowlist-blocks-a-subagent-model
[effort]: https://code.claude.com/docs/en/sub-agents#choose-an-effort-level
[models]: https://code.claude.com/docs/en/model-config
[overrides]: https://code.claude.com/docs/en/model-config#override-model-ids-per-version
[rules]: https://code.claude.com/docs/en/memory#organize-rules-with-claude/rules/
[scope]: https://code.claude.com/docs/en/sub-agents#choose-the-subagent-scope

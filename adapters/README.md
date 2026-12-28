# Worker roles

Workflow Kit includes optional worker roles for Codex and Claude Code. Use this
guide to install and customize them in your project. The
[workflow](../workflow/README.md) also works without them.

- [Install roles](#install-roles).
- [Use a different model or instructions](#use-a-different-model-or-instructions).
- Contributors to Workflow Kit: [work on the roles](#work-on-the-roles).

## Install roles

1. [Install the command](../docs/setup/README.md#manage-published-releases).
2. Install the roles with `--host`:
   - Without a managed installation:
     [install in your project](../docs/setup/README.md#install-in-your-project).
   - With one: [choose your hosts](../docs/setup/README.md#choose-your-hosts) to
     add, change or remove hosts.
3. Check the roles for [Codex](codex/README.md#check-the-roles) or
   [Claude Code](claude/README.md#check-the-roles).

To have each person create their own copies instead of committing the roles,
[keep them out of Git](../docs/setup/README.md#keep-roles-out-of-git). To ignore
the kit's skills and whole host folders too, use
[`--local`](../docs/setup/README.md#keep-host-files-out-of-git).

## Roles

| Role | Assigned step |
| --- | --- |
| `planner` | Research and planning |
| `implementer` | Implementation, fixes and self-review |
| `verifier` | Verification |
| `reviewer` | Independent general and specialist review, and rechecks |
| `synthesizer` | Review synthesis and dispositions, when needed |
| `classifier` | Risk assessment and reassessment, when needed |
| `artifact-writer` | Documentation and work record preparation, when needed |
| `publisher` | Authorized publication, when needed |

See [when to use each worker](../workflow/delegation.md#when-to-use-each-worker).
Request a role by its name and follow the
[delegation procedure](../workflow/delegation.md). If a role is missing or
incompatible, use a fresh general-purpose worker with the same instructions
when project rules allow it. Otherwise follow the
[worker unavailability route](../workflow/delegation.md#worker-unavailability).

Roles describe responsibilities. They grant no permissions, and the host's own
controls still apply.

## Use a different model or instructions

Do not edit an installed role. While one is edited, the command refuses to
change the release or the hosts. Make your own role instead.

1. Copy the installed file, for example `.claude/agents/implementer.md` to
   `.claude/agents/my-implementer.md`.
2. Change its `name` to one that is not in the table above, then change the
   model, effort or instructions.
3. In your project's instructions, such as `AGENTS.md`, say which work goes to
   your role. In `AGENTS.md`, write it outside the kit's block, which runs from
   `<!-- workflow-kit:start -->` to `<!-- workflow-kit:end -->`.

The manager leaves your file alone. To make every installed file your project's
own instead, [eject](../docs/setup/README.md#remove-or-eject-the-managed-installation).
The manager removes its records and no longer updates the files, so you manage
versions yourself.

## Work on the roles

`workflow-kit` creates each host's role files from `roles.toml` and that host's
`role.tmpl`. Projects get a change when they select a release that has it.

| File | Contents |
| --- | --- |
| [roles.toml](roles.toml) | Models for each host, and each role's description, tier, effort and instructions |
| [codex/role.tmpl](codex/role.tmpl), [claude/role.tmpl](claude/role.tmpl) | The layout of each host's role file |
| [roles.py](../src/workflow_kit/manager/roles.py) | The supported hosts, their folders and file suffixes, and the rule for role names |

### Try the roles in a checkout

From the root of a Workflow Kit checkout:

1. Preview, then write the roles for both hosts.

   ```sh
   uv run workflow-kit roles
   uv run workflow-kit roles --apply
   ```

2. Repeat after each change to the sources.

The roles come from your working copy, including uncommitted edits. The command
adds or replaces the kit's role files in `.codex/agents/` and `.claude/agents/`,
which Git ignores. It also refreshes any
[GitHub read permission files](../scripts/permissions/github-reads.md#in-a-workflow-kit-checkout)
that the checkout already has. If it is interrupted, use
[`uv run workflow-kit recover`](../docs/setup/manager.md#recover-interrupted-changes).

### Change a role or model

1. Edit [roles.toml](roles.toml).

   - **Model.** Change `advanced` or `general` under `[models.<host>]`. This
     affects every role in that tier.
   - **Tier.** Set `tier` to `advanced` or `general`.
   - **Effort.** Set `effort` to `low`, `medium`, `high`, `xhigh` or `max`. Both
     hosts accept these levels, but a model may not support all of them.
   - **Instructions.** Leave out backslashes and triple double quotes. Refer to
     guides by their full path, such as `workflow/risk.md`. Installation changes
     it to `.workflow-kit/workflow/risk.md`.

2. [Try the roles](#try-the-roles-in-a-checkout).

Templates allow only `$name`, `$description`, `$model`, `$effort` and
`$instructions`. They must not set permissions, tools or hooks.

### Add or remove a role

1. Add, remove or rename the `[roles.<name>]` table in [roles.toml](roles.toml).
   A name is lowercase words joined by hyphens, such as `artifact-writer`.
2. Update the [role table](#roles) and the tables in
   [delegation](../workflow/delegation.md#worker-reading) to match. No code or
   test needs to change.
3. [Try the roles](#try-the-roles-in-a-checkout). `workflow-kit roles` does not
   delete the files of a role that you removed or renamed, so delete them from
   `.codex/agents/` and `.claude/agents/` yourself.

The tests require each role's instructions to cite `workflow/handoff.md` and to
match its row in the reading table. Every cited guide and section must exist.

In a project, the preview of the change of release lists the files it adds and
removes, and rollback reverses them. The command refuses the new release, and
changes nothing, if the project has its own role with the same name as a new
role, or has edited a role that the release removes.

### Add a host

1. Add a `Host` entry at the end of `HOSTS` in
   [roles.py](../src/workflow_kit/manager/roles.py), with its label, folder,
   file suffix and a function that reads a role's name. The suffix has one part,
   such as `.md`. Keep the order of the existing entries, because installations
   store hosts in that order.
2. Add the host to `DIRECTORIES` in
   [skills.py](../src/workflow_kit/manager/skills.py), with its skills folder,
   and to `_DESTINATIONS` in
   [permissions.py](../src/workflow_kit/manager/permissions.py), with `()` if it
   gets no GitHub read permissions. Commands fail with a `KeyError` without
   these entries.
3. Add `[models.<host>]` to [roles.toml](roles.toml) and create
   `adapters/<host>/role.tmpl`. `--host` then accepts the new host.
4. Add the host's agents folder to `.gitignore`, without a trailing slash.
5. Add `adapters/<host>/README.md`, update the setup guides and extend the
   tests. Check that the host accepts the effort levels above.

`--local` ignores only the whole folders listed in `FOLDERS` in
[gitignore.py](../src/workflow_kit/manager/gitignore.py). If the new host uses
another one, plan that change first. Adding a folder to the list makes existing
`--local` projects report their `.gitignore` lines as edited.

Older commands ignore the new host and can still install the others. They cannot
read an installation that names it, so users must update the command first.

### Remove a host

1. Set `retired=True` on its entry in `HOSTS`. Keep the entry, because the
   command needs it to read and clean up existing installations.
2. Delete `[models.<host>]` from [roles.toml](roles.toml) and the
   `adapters/<host>/` folder. The fixtures in
   `tests/tooling/test_manager_hosts.py` copy the host's template, so give them
   their own copy first.
3. Update the setup guides and the tests that install the host.

`--host` and `workflow-kit roles` then leave the host out. Projects that use it
can still check status, uninstall, eject and switch. Selecting a release without
its roles stops until the user chooses other hosts or `--host none`.

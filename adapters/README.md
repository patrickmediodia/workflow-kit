# Worker roles

Workflow Kit includes optional worker roles for Codex and Claude Code.
The [workflow](../docs/workflow.md) also works without them.

- [Install roles](#install-roles) in your project.
- [Use a different model or instructions](#use-a-different-model-or-instructions).
- [Work on the roles](#work-on-the-roles) in a Workflow Kit checkout.

## Install roles

[Install the manager](../docs/setup.md#manage-published-releases), then name
your hosts. Roles need a release after v0.2.0.

```sh
workflow-kit init --host codex claude
workflow-kit init --host codex claude --apply
```

The first command previews the files and the second writes them. In a project
that already has a managed installation, replace `init` with `use`. See
[choose your hosts](../docs/setup.md#choose-your-hosts) to add, change or
remove hosts later.

You commit the roles by default. To have each person create their own copies
instead, [keep them out of Git](../docs/setup.md#keep-roles-out-of-git). If you
cloned such a project, [create the roles](../docs/setup.md#set-up-a-cloned-project).

Then follow the check for [Codex](codex/README.md#check-the-roles) or
[Claude Code](claude/README.md#check-the-roles).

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

See [when to use each worker](../docs/workflow/delegation.md#when-to-use-each-worker).
Request a role by its name and follow the
[delegation procedure](../docs/workflow/delegation.md). If a role is missing or
incompatible, use a fresh general-purpose worker with the same instructions
when project rules allow it. Otherwise follow the
[worker unavailability route](../docs/workflow/delegation.md#worker-unavailability).

Roles describe responsibilities. They grant no permissions, and the host's own
controls still apply.

## Use a different model or instructions

Editing an installed role blocks later release and host changes. Make your own
role instead.

1. Copy the installed file, for example `.claude/agents/implementer.md` to
   `.claude/agents/my-implementer.md`.
2. Change its `name` to one that is not in the table above, then change the
   model, effort or instructions.
3. Name your role in your project's dispatch guidance.

The manager leaves your file alone. To take over every installed file instead,
[eject](../docs/setup.md#remove-or-eject-the-managed-installation). The manager
then no longer updates them.

## Work on the roles

Each role is defined once, for all hosts. The repository holds no finished role
files. `workflow-kit` creates them from these sources.

| File | Contents |
| --- | --- |
| [roles.toml](roles.toml) | Models for each host, and each role's description, tier, effort and instructions |
| [codex/role.tmpl](codex/role.tmpl), [claude/role.tmpl](claude/role.tmpl) | The layout of each host's role file |
| [roles.py](../src/workflow_kit/manager/roles.py) | The supported hosts, their folders and file suffixes, and the rule for role names |

### Try the roles in a checkout

From the root of a Workflow Kit checkout, preview and then write the roles for
both hosts.

```sh
uv run workflow-kit roles
uv run workflow-kit roles --apply
```

This uses your working copy, including uncommitted edits. It adds or replaces
only the kit role files in `.codex/agents/` and `.claude/agents/`. Git ignores
both folders. Run it again after each change to the sources. If it is
interrupted, use
[`uv run workflow-kit recover`](../docs/setup/manager.md#recover-interrupted-changes).

**If `.codex/agents` is a link** from earlier setup instructions, the command
stops. Remove the link, then retry. Do not add a trailing slash.

```sh
rm .codex/agents
uv run workflow-kit roles --apply
```

You can leave the old `/.codex/agents` line in `.git/info/exclude`.

### Change a role or model

Edit [roles.toml](roles.toml), then
[try the roles](#try-the-roles-in-a-checkout).

- **Model.** Change `advanced` or `general` under `[models.<host>]`. This
  affects every role in that tier.
- **Tier.** Set `tier` to `advanced` or `general`.
- **Effort.** Set `effort` to `low`, `medium`, `high`, `xhigh` or `max`. Both
  hosts accept these levels, but a model may not support all of them.
- **Instructions.** Leave out backslashes and triple double quotes. Refer to
  guides as `docs/workflow/…`. Installation changes these to
  `.workflow-kit/docs/workflow/…`.

Templates allow only `$name`, `$description`, `$model`, `$effort` and
`$instructions`. They must not set permissions, tools or hooks. Projects receive
the change with the next release they select.

### Add or remove a role

Add, remove or rename the `[roles.<name>]` table in [roles.toml](roles.toml),
then [try the roles](#try-the-roles-in-a-checkout). A name is lowercase words
joined by hyphens, such as `artifact-writer`. Update the [role table](#roles)
and the tables in [delegation](../docs/workflow/delegation.md#worker-reading)
to match. No code or test needs to change.

The tests require each role's instructions to cite `docs/workflow/handoff.md`
and to match its row in the reading table. Every cited guide and section must
exist.

Projects get the change when they select a release that has it. The preview
lists the files it adds and removes, and rollback reverses them. The command
stops without changes if a project already has its own role with a new name, or
has edited a role that the release removes.

In a checkout, `workflow-kit roles` does not delete the files of a role you
removed or renamed. Delete them from `.codex/agents/` and `.claude/agents/`
yourself.

### Add a host

1. Add a `Host` entry at the end of `HOSTS` in
   [roles.py](../src/workflow_kit/manager/roles.py), with its label, folder,
   file suffix and a function that reads a role's name. The suffix has one part,
   such as `.md`. Keep the order of the existing entries, because installations
   store hosts in that order. `--host` then accepts the new host.
2. Add `[models.<host>]` to [roles.toml](roles.toml) and create
   `adapters/<host>/role.tmpl`.
3. Add the host's agents folder to `.gitignore`, without a trailing slash.
4. Add `adapters/<host>/README.md`, update the setup guides and extend the
   tests. Check that the host accepts the effort levels above.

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

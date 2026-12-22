# Worker roles

Workflow Kit includes eight optional worker roles for Codex and Claude Code.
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

Then follow the check for [Codex](codex/README.md#check-the-roles) or
[Claude Code](claude/README.md#check-the-roles).

## Roles

| Role | Assigned step |
| --- | --- |
| `planner` | Research and planning |
| `implementer` | Implementation, fixes and self-review |
| `verifier` | Verification and rechecks |
| `reviewer` | Independent general and specialist review |
| `synthesizer` | Review synthesis and dispositions |
| `classifier` | Risk assessment and reassessment |
| `artifact-writer` | Documentation and work record preparation |
| `publisher` | Authorized publication |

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
| [roles.py](../src/workflow_kit/manager/roles.py) | The fixed lists of roles, hosts and output paths |

### Try the roles in a checkout

From the root of a Workflow Kit checkout, preview and then write the roles for
both hosts.

```sh
uv run workflow-kit roles
uv run workflow-kit roles --apply
```

This uses your working copy, including uncommitted edits. It adds or replaces
only the eight kit role files in each of `.codex/agents/` and
`.claude/agents/`. Git ignores both folders. Run it again after each change to
the sources. If it is interrupted, use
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
`$instructions`. Projects receive the change with the next release they select.

### Add or remove a role

1. Add or remove the `[roles.<name>]` table in [roles.toml](roles.toml).
2. Make the same change to `NAMES` in
   [roles.py](../src/workflow_kit/manager/roles.py).
3. Update the [role table](#roles) and the role names and counts in
   `tests/tooling/test_manager_roles.py` and
   `tests/tooling/test_manager_hosts.py`.

The list in the command must match the list in the release. This breaks existing
use in both directions, so plan a migration first.

- A command cannot install roles from a release with a different list.
- A command cannot read an installation whose roles differ from its list, even
  for `status` or `uninstall`. Users must first run
  `workflow-kit use --host none --apply` with their current command, then update
  it and select their hosts again.

### Add or remove a host

1. Add a `Host` entry at the end of `HOSTS` in
   [roles.py](../src/workflow_kit/manager/roles.py), with its label, folder,
   file suffix and a function that reads a role's name. `--host` then accepts
   it.
2. Add `[models.<host>]` to [roles.toml](roles.toml) and create
   `adapters/<host>/role.tmpl`.
3. Add the host's agents folder to `.gitignore`, without a trailing slash.
4. Add `adapters/<host>/README.md`, update the setup guides and extend the
   tests. Check that the host accepts the effort levels above.

Older commands ignore the new host and can still install the others.

To remove a host, reverse these steps. A command cannot read an installation
that names a host it does not know, either now or in the release it would roll
back to. Users of that host must uninstall with their current command, then
update it and install again.

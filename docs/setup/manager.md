# Managed installation reference

For normal installation, version changes and removal, see the
[setup guide](../setup.md#manage-published-releases).

## Release selection and provenance

The manager lists published stable `vMAJOR.MINOR.PATCH` releases from
`patrickmediodia/workflow-kit` in descending numeric order. Each requires a
maintainer-approved full 40-character commit SHA from one of these sources:

- the release notes (`Approved-Commit:`)
- an independently approved release record (`--approved-commit`)

A tag alone is insufficient. The manager verifies the tag resolves to that SHA
and reads expected regular files from its Git tree without executing release
code. Any of these stops the operation:

- conflicting pins
- unavailable releases
- unsupported layouts

The manifest records the version, commit, components, owned paths and SHA-256
checksums, marker ownership and the previous successful selection.

## Hosts and templates

See [choose your hosts](../setup.md#choose-your-hosts) and
[add templates](../setup.md#add-templates) for the commands. Hosts and templates
you do not mention stay as they are, including when you change release. The
manager adapts paths in templates and roles to `.workflow-kit/` and never
replaces a file that it did not install, even an identical one.

Project settings, `CLAUDE.md`, CI, permissions, skills and trust stay under your
control. The manager does not edit them.

## Local roles

See [keep roles out of Git](../setup.md#keep-roles-out-of-git) to switch, and
[set up a cloned project](../setup.md#set-up-a-cloned-project) to create the
roles. The manifest stores the choice and the role checksums, so pull requests
show role changes only as checksums.

The manager creates a `.gitignore` in each host's agents folder. It ignores
itself and the kit's roles. Git still sees your own roles and settings, and
`.claude/rules/workflow-kit.md`, which you commit. Do not edit or delete the
`.gitignore`. Without it, outdated roles count as edited, and you must
delete them before `roles` can create new ones.

### Create or refresh roles

`workflow-kit roles` gets roles from the pinned commit on GitHub, and works
offline if nothing is needed. What it does depends on the project:

- **Local roles.** It creates missing roles, replaces outdated ones and removes
  those the project no longer uses.
- **Committed roles.** It restores missing roles and removes what is left over
  from local roles.

It never changes other installed files. If `.claude/rules/workflow-kit.md` is
missing or edited, [restore it](#edited-files), for example from Git.

`init`, `use`, `upgrade` and `rollback` also refresh local roles. `eject` stops
until they are up to date.

| Where | What to do |
| --- | --- |
| New clone, or after a pull or branch switch | Run `workflow-kit status`. If it lists roles to create or refresh, run `workflow-kit roles --apply`. |
| Git worktree | Run it in each worktree. Without a `.claude/agents` folder there, Claude Code [uses the main checkout's roles][worktrees], which may be from another release. |
| CI | Needed only if a job uses the roles. |
| Cloud session | Run it in the session or a setup script. The environment needs Python 3.14 and Git access to the Workflow Kit repository. A [cached setup][cloud] can leave roles outdated. |

### Edited local roles

Do not edit these files. Git can overwrite ignored files without warning when
you switch to or merge a branch that tracks them.
[Make your own role](../../adapters/README.md#use-a-different-model-or-instructions)
instead. If a command stops at an edited role, follow its message.

| Message | What to do |
| --- | --- |
| `Edited: … move them to a role with a new name` | Copy your changes to a role with a new filename and `name`, delete the edited file, then retry |
| `Edited: … It is no longer a kit role` | Delete it, or move it out of the folder, retry, then move it back. This also applies to your own role under a former kit filename. |

### After someone uninstalls or ejects

Git does not remove ignored files from other clones, and `workflow-kit roles`
cannot do it once the manifest is gone. If you are reinstalling, `init` handles
unedited files itself. Otherwise, after pulling the change:

1. In `.claude/agents/` and `.codex/agents/`, find the `.gitignore` that starts
   with `# Created by workflow-kit`.
2. After an uninstall, delete the roles it lists.
3. Delete that `.gitignore`.

### Return to v0.3.0 or earlier

Uninstall with the newer command, then install with the older one. Otherwise,
the older commands stop in these cases:

| Project has | Message |
| --- | --- |
| Local roles in the current or previous selection, even with no hosts | `Invalid component selection.`, or `No adapters/roles.toml here` from the v0.3.0 `roles` command |
| `.claude/rules/workflow-kit.md` installed | `Manifest ownership does not match selected files.` |

`use --no-local-roles` is not enough, because the previous selection still uses
local roles.

[cloud]: https://code.claude.com/docs/en/cloud-environments
[worktrees]: https://code.claude.com/docs/en/worktrees

## Role conflicts

Installing or changing roles for a host stops, without changes, if the project
already has one of these. Kit roles are the ones in the release you select. The
message names the file.

| Found | What to do |
| --- | --- |
| A file where a kit role goes, such as `.claude/agents/planner.md` | Move or remove it |
| A file at `.claude/rules/workflow-kit.md` | Move or remove it |
| A role with a kit role's `name`, in any file or subfolder of the host's agents folder | Rename the role or remove the file |
| A kit role name under `[agents]` in `.codex/config.toml` | Rename or remove the entry |
| A Codex role or `.codex/config.toml` that is not valid TOML | Fix it |
| A link to the agents folder, or a linked folder or role file inside it | Remove the link, not its target |
| A link at `.codex` or `.claude` itself, reported as `Unsafe path` | Remove the link, not its target |
| With local roles, a `.gitignore` in the agents folder that the kit did not create, or that was edited | Move its rules to another `.gitignore`, then delete it |

Each run reports the first problem it finds, so preview again after each fix.
You can also choose hosts without that one.

The check has limits.

- It reads only this project's `.codex/` and `.claude/agents/`. Check personal,
  organization and parent-folder roles yourself. See the
  [Codex](../../adapters/codex/README.md#name-conflicts) and
  [Claude Code](../../adapters/claude/README.md#name-conflicts) notes.
- For Claude Code, it finds plain or quoted `name:` lines in frontmatter. It can
  miss unusual YAML spellings. Run `/doctor` in Claude Code to find any
  duplicates.

## Edited files

If you edit or delete an installed file, release and host changes stop and name
it. Run `workflow-kit status` to list every edit, then restore the files, for
example from Git. To keep a changed role,
[make it your own](../../adapters/README.md#use-a-different-model-or-instructions).
Missing or outdated [local roles](#local-roles) do not stop these changes.

## Version changes

Version changes work as follows:

- Switches check installed checksums and the root marker. If the releases have
  different roles, a switch adds and removes the matching files.
- Rollback fetches and verifies the previous recorded release pin, then makes
  the former current selection the previous one. It also restores that
  selection's hosts and templates. Missing history blocks rollback.
- Reapplying an identical selection leaves files and history unchanged, except
  that it refreshes [local roles](#local-roles).

To plan and review the change, follow the
[Workflow Kit upgrade route](../workflow/risk.md#workflow-kit-upgrades). With
local roles, first run `workflow-kit roles --apply` in each clone or worktree
used for its checks. Otherwise `status` lists missing or outdated roles.

When changing guidance that requires state publication:

- Reconcile pending publication before switching.
- Use the matching reporting tools, preserve state and history, and verify
  current state before dispatch.
- Reassess in-flight review requirements against the adopted risk rules,
  retaining agreed minimum requirements and applicable prior evidence.
- Follow the [cutover procedure](../monitor.md#recovery-and-rollback).

## Upgrade from v0.2.0 or earlier

Releases after v0.2.0 change how roles are installed. Update the command first,
then the project.

1. [Update the command](../setup.md#update-the-command). Everyone who
   runs it in the project needs the new version. The v0.2.0 command cannot read
   an installation that has, or had just before, Claude Code roles.
2. If you copied any roles by hand,
   [replace them](#replace-roles-you-copied-by-hand).
3. Preview with `workflow-kit upgrade`, then repeat with `--apply`. Codex roles
   you installed with the manager are kept. Add `--host codex claude` to also
   install Claude Code roles.
4. Check your own `AGENTS.md`, `CLAUDE.md`, dispatch guidance and customized
   roles. Replace any line that tells workers to read the workflow index with
   "Workers follow their brief and role." Update skills you copied.

What changed:

| Before | Now |
| --- | --- |
| `--codex` | `--host codex` |
| `--no-codex` | `--host none`, or name only the hosts to keep |
| `use` always needed a tag | `use` without a tag keeps the installed release |
| Claude Code roles copied by hand | `--host claude` |
| Role files to copy from `adapters/` | [Created on install](../../adapters/README.md) |

If a command stops:

| Message | What to do |
| --- | --- |
| `Missing release file: adapters/codex/agents/…` | Update the command |
| `Invalid component selection.` | Update the command |
| `Unsupported workflow documentation layout.` | Update the command |
| `Manifest ownership does not match selected files.` from the v0.2.0 or v0.3.0 command | Update the command |
| `Unsupported destination: …` | Update the command, then run `workflow-kit recover` again |
| `… has no worker roles for …` | Choose a release after v0.2.0, or add `--host none` |

The new command cannot install roles from v0.2.0 or earlier, so `rollback` to
one of them with roles also stops. Go back without roles instead.

```sh
workflow-kit use v0.2.0 --host none
```

To get the v0.2.0 Codex roles back, apply the command above, then run
`workflow-kit use v0.2.0 --codex` with the v0.2.0 command. This works only if
neither the current nor the previous selection includes Claude Code.

### Replace roles you copied by hand

The manager does not take over copied roles.

1. Commit or back up the copies.
2. To keep a customized role, give it a `name` and filename that no
   [kit role](../../adapters/README.md#roles) uses. Update any dispatch guidance
   that names it.
3. Delete the other copied kit roles from `.codex/agents/` or
   `.claude/agents/`. Leave unrelated roles in place.
4. Preview the command for your project, then repeat with `--apply`.

   | Project has | Command |
   | --- | --- |
   | No managed installation | `workflow-kit init --host codex claude` |
   | v0.2.0 or earlier | `workflow-kit upgrade --host codex claude` |
   | A later release | `workflow-kit use --host codex claude` |

## Manual uninstall or eject

If [automatic exit](../setup.md#remove-or-eject-the-managed-installation) is
blocked:

1. Save a project snapshot.
2. Reconcile the marker and local edits by hand.
3. Check manifest paths against the
   [installation layout](../setup.md#manage-published-releases) and verify
   ownership, including external templates and roles, against recorded SHA-256
   checksums. If the manifest is missing or unreliable, establish ownership from
   a reviewed snapshot before deletion.

Then uninstall or eject:

- **Uninstall.** Remove only unchanged owned files and the exact marked root
  block, including the added newline if marker `separator` is true. Remove
  the root entry only if `root_created` is true and the entry becomes empty.
  Keep modified and unknown files.
- **Eject.** Keep the installed guidance, license and integrations. Remove
  the marker delimiters and retain the ordinary link.

Remove the manifest after reconciling paths. Remove only empty kit directories.
Verify that remaining guidance and integrations resolve, review the changes
and record the exit.

## Recover interrupted changes

This also applies to an interrupted `workflow-kit roles --apply`, in a project or
a Workflow Kit checkout.

Reserve `.workflow-kit.transaction/` in the project root for the temporary
recovery journal. If interrupted, preserve it, confirm the original process
has exited and stop other project writers. POSIX hosts enforce mutual
exclusion with a directory lock. Prevent concurrent recovery yourself
on other hosts.

```sh
workflow-kit recover
```

The preview shows whether each file will be added, updated or removed. Review
it, then repeat with `--apply` and check status. The result depends on the
interrupted change:

- **Uncommitted.** Recovery restores the earlier file state.
- **Committed.** The changes stay applied.

A success with a cleanup warning means recovery will finish removing the journal
and empty managed directories.

Later edits can block recovery of an uncommitted change. The preview then stops
and names the file. To continue:

1. Preserve the journal and current files.
2. Compare snapshots, expected results and current state, then reconcile local
   edits before retrying. Use project history or your backup if needed.
3. Review the restored files before resuming.

## Migrate an existing installation

The manager detects likely copied installs by `LICENSE.workflow-kit` or
recognizable `docs/workflow.md` content and blocks initialization while
those signals remain. Confirm ownership using source content.

1. Record the prior revision and components. Back up all project files,
   including uncommitted and untracked work, outside the project. Compare
   adopted files with the [standalone file list](standalone.md#default-files)
   and optional components at the verified prior revision.
2. Retire confirmed exact copies from the entry, guide, separate license and
   selected integrations. Separate shared and local instructions in a
   customized `AGENTS.md`. Keep local additions from modified files in
   project-owned paths and update links. Preserve local rules, approvals,
   license notices, settings and permissions. Resolve conflicting managed
   destinations or leave those components unmanaged.
3. [Preview and apply installation](../setup.md#manage-published-releases).
   Inspect every destination and the entry block. Check status, update links
   to the managed directory and [verify adoption](../setup.md#review-adoption).
   Confirm matching reporting tools and reconcile existing work as described
   under [version changes](#version-changes).
4. Review the diff against the snapshot with the maintainer. Record both
   revisions and reconciled paths.

To reverse migration:

1. Compare the snapshot with current files and preserve subsequent local edits.
2. Restore the prior guidance, integrations, entry and references from the
   snapshot, removing only reviewed managed additions.
3. Recheck local policy, license and workflow routes before recording the
   reversal.

The manager's `rollback` restores only a previous managed selection.

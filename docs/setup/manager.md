# Managed installation reference

For normal installation, version changes and removal, see the
[setup guide](README.md#manage-published-releases).

## Release selection and provenance

The manager installs only published stable `vMAJOR.MINOR.PATCH` releases from
`patrickmediodia/workflow-kit`. Each requires a maintainer-approved full
40-character commit SHA from one of these sources:

- the release notes (`Approved-Commit:`)
- an independently approved release record (`--approved-commit`)

A tag alone is insufficient. The manager verifies the tag resolves to that SHA
and reads expected regular files from its Git tree without executing release
code. It stops on conflicting pins, unavailable releases or an unsupported set
of guides.

The manifest records the version, commit, components, owned paths and SHA-256
checksums, marker ownership and the previous successful selection.

## Hosts and templates

[Hosts](README.md#choose-your-hosts) and
[templates](README.md#add-templates) you do not mention stay as they are when
you change release. The manager adapts paths in templates and roles to
`.workflow-kit/`. It never replaces a file that it did not install, even an
identical one, or edits project settings, `CLAUDE.md`, CI or trust.

- Outside its own files, it changes only its marked blocks in `AGENTS.md` and,
  under [`--local`](#local-host-files), `.gitignore`.
- It adds permissions only as the separate files of the
  [GitHub reads](#github-reads) setting.

## Local roles

See [keep roles out of Git](README.md#keep-roles-out-of-git) to switch in
either direction, and
[set up a cloned project](README.md#set-up-a-cloned-project) to create or
refresh roles. `init`, `use`, `upgrade` and `rollback` also refresh them.

- **Edits.** Do not edit local roles. Git can overwrite ignored files without
  warning when you switch to or merge a branch that tracks them.
  [Make your own role](../../adapters/README.md#use-a-different-model-or-instructions)
  instead. If you keep a role that the kit no longer installs, give it a new
  filename. Otherwise `workflow-kit roles` can delete it in other clones.
- **`.gitignore`.** The manager creates one in each host's agents folder, for the
  kit's roles and itself. Do not edit or delete it. Without it, outdated roles
  count as edited, and you must delete them before you can refresh.
- **Git worktrees.** Create the roles in each one. Without a `.claude/agents`
  folder there, Claude Code [uses the main checkout's roles][worktrees], which
  may be from another release.
- **CI.** Create the roles only if a job uses them.
- **Cloud sessions.** Create the roles in the session or a setup script. This
  needs Python 3.14 and Git access to the Workflow Kit repository. A
  [cached setup][cloud] can leave roles outdated.

**After someone uninstalls or ejects,** Git leaves ignored files in other clones.
Pull the change, then clean up in `.claude/agents/` and `.codex/agents/`, and
under [`--local`](#local-host-files) also in `.claude/skills/` and
`.agents/skills/`:

1. Find the `.gitignore` that starts with `# Created by workflow-kit`.
2. After an uninstall, save any edits, then delete the files it lists.
3. Delete that `.gitignore`.

[cloud]: https://code.claude.com/docs/en/cloud-environments
[worktrees]: https://code.claude.com/docs/en/worktrees

## Local host files

[Keep host files out of Git](README.md#keep-host-files-out-of-git) covers setup
and switching. The rules for [local roles](#local-roles) apply to the kit's
skills too:

- Do not edit them.
- Fetch them in each worktree.
- In CI, fetch them only if a job uses them.

| Host | Roles | Skills |
| --- | --- | --- |
| Codex | `.codex/agents/` | `.agents/skills/` |
| Claude Code | `.claude/agents/` | `.claude/skills/` |

`.claude/rules/workflow-kit.md` is not installed, because a fresh clone would
lack it. The link in `AGENTS.md` loads the workflow instead. Skills run only
when you invoke them.

### Supported releases

- `--local` needs a release newer than v0.4.0. Earlier releases have no session
  start step, so `init`, `use`, `upgrade` and `rollback` refuse it for them.
- To go back to such a release, run `workflow-kit use '<tag>' --no-local`.

### Session start

The [start step](../../AGENTS.md#start-of-a-session) in
`.workflow-kit/AGENTS.md` fetches roles and skills.

- When all of them are current, it writes nothing and needs no network.
- An agent could skip the step. To check, run `workflow-kit status`.

| When | What happens |
| --- | --- |
| No command or Python 3.14 | Work continues without the missing roles and skills. See [set up a cloned project](README.md#set-up-a-cloned-project). |
| The command is too old | It reports `Invalid component selection.` [Update it](README.md#update-the-command). |
| No network | Nothing changes |
| A kit role or skill was edited, or a skill of your own has a kit skill's name | The command names the file and changes nothing |
| Another session is fetching, or a change was interrupted | The command stops. See [recovery](#recover-interrupted-changes). |

### Prompts and restarts

- By default, Claude Code asks before it runs the command. You can choose not to
  be asked again in this repository.
- If you decline a prompt, the agent continues without the roles and skills.
- The manager does not change permission settings.
- Codex's default sandbox has no network access, and blocks writes to `.codex/`
  and `.agents/` even when they do not exist. The fetch fails without asking for
  approval. When there is something to fetch, run `workflow-kit roles --apply`
  in your own terminal, then restart Codex.
- A running session may not see new roles or skills. After the first fetch in a
  clone or worktree, and whenever a role or skill is missing, restart it.

### What you trust

Whoever can change `.workflow-kit/manifest.json` on a branch you open chooses
the release and hosts that your agent fetches. They cannot supply their own
text:

- Roles and skills come only from the Workflow Kit repository, and the version tag, commit
  and checksums must all match.
- Only roles, skills and their checksum files are written. No permission files
  are fetched.
- A skill may hold only `SKILL.md`, `agents/openai.yaml` and Markdown files in
  `assets/`. It may set only its name, its description and that you invoke it,
  and may not run a command while it loads. A release with anything else needs a
  newer command.

Such a person can choose an older release. `roles` does not compare the commit
with the approval in the release notes, so you also trust whoever can publish
version tags in the Workflow Kit repository.

### Limits

- Git keeps tracking files that it already tracks. Add your own new files in the
  host folders with `git add -f`.
- A skill that you copied by hand, or one of your own with a kit skill's folder
  name, stops the command until you move or remove it. In a clone, an identical
  copy is accepted.
- Only the project's folders are compared. In Claude Code, a personal skill with
  the same name [wins][skills], so remove old copies from `~/.claude/skills/`.
- In a worktree, once it has the kit's skills, Claude Code lists only that
  worktree's skills, not other ignored skills from the main checkout.
- `eject` keeps the files, and Git then shows them.

[skills]: https://code.claude.com/docs/en/skills

## GitHub reads

`--github-reads` installs the
[GitHub read permissions](../../scripts/permissions/github-reads.md) from the
selected release, as managed files. The manager accepts only the GitHub reads it
knows. A release that lists anything else needs a newer command.

The command stops without changes if:

- the project already has its own file at one of the
  [installed paths](../../scripts/permissions/github-reads.md#installed-files)
- an installed permission file was edited or deleted
- the selected release has no list of reads
- the project uses [`--local`](#local-host-files)

See [change releases, turn it off or leave](../../scripts/permissions/github-reads.md#change-releases-turn-it-off-or-leave)
for rollback, uninstall, eject and older commands.

## Role conflicts

Installing or changing roles for a host stops, without changes, if the project
already has one of these. Kit roles are the ones in the release you select.

| Found | What to do |
| --- | --- |
| A file where a kit role or `.claude/rules/workflow-kit.md` goes | Move or remove it |
| Under [`--local`](#local-host-files), a file where a kit skill goes, or a `.gitignore` in a skills folder that the kit did not create | Move or remove it |
| A role with a kit role's `name`, in any file or subfolder of the host's agents folder | Rename the role or remove the file |
| A kit role name under `[agents]` in `.codex/config.toml` | Rename or remove the entry |
| A Codex role or `.codex/config.toml` that is not valid TOML | Fix it |
| A link at `.agents`, `.codex` or `.claude` (reported as `Unsafe path`), the agents folder, or a folder or role file inside it | Remove the link, not its target |

Each run reports the first problem it finds, so preview again after each fix.
You can also choose hosts without that one.

The check reads only this project's `.codex/` and `.claude/agents/`, and can
miss unusual YAML spellings of a Claude Code role's `name`. Check for duplicates, and
for personal, organization and parent-folder roles, yourself. See the
[Codex](../../adapters/codex/README.md#name-conflicts) and
[Claude Code](../../adapters/claude/README.md#name-conflicts) notes.

## Edited files

Release and host changes stop if you edit or delete an installed file or the
marked block in `AGENTS.md`.

- Run `workflow-kit status` to list every edit, then restore the files, for
  example from Git.
- Under [`--local`](#local-host-files), changes also stop if the kit's lines in
  `.gitignore` were edited. Restore the block or delete all of it.
- To keep a changed role,
  [make it your own](../../adapters/README.md#use-a-different-model-or-instructions).
- Missing or outdated [local roles](#local-roles) do not stop these changes.

## Version changes

- Rollback fetches and verifies the previous recorded release pin, then makes
  the former current selection the previous one. It needs a previous selection.
- Reapplying an identical selection leaves files and history unchanged, except
  that it refreshes [local roles](#local-roles).

To plan and review the change, follow the
[Workflow Kit upgrade route](../../workflow/risk.md#workflow-kit-upgrades). With
local roles, first run `workflow-kit roles --apply` in each clone or worktree
used for its checks.

When changing guidance that requires state publication:

- Before switching, reconcile pending publication and follow the
  [cutover procedure](../monitor/README.md#recovery-and-rollback). Use the matching
  reporting tools, preserve state and history, and verify current state before
  dispatch.
- Reassess in-flight review requirements against the adopted risk rules,
  retaining agreed minimum requirements and applicable prior evidence.

## Manual uninstall or eject

If [automatic exit](README.md#remove-or-eject-the-managed-installation) is
blocked:

1. Save a project snapshot.
2. Reconcile the marker and local edits by hand.
3. Check manifest paths against the
   [installation layout](README.md#install-in-your-project) and verify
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

Under [`--local`](#local-host-files), both also remove the lines in `.gitignore`
from `# workflow-kit:start` to `# workflow-kit:end`.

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

Review the preview, then repeat with `--apply` and check status. If the
interrupted change was not committed, recovery restores the earlier files. If it
was, for example after a cleanup warning, the changes stay applied and recovery
only finishes the cleanup.

If the preview reports `Local edits prevent recovery`:

1. Preserve the journal and current files.
2. Compare snapshots, expected results and current state, then reconcile local
   edits before retrying. Use project history or your backup if needed.
3. Review the restored files before resuming.

## Migrate an existing installation

`init` stops while the project has `LICENSE.workflow-kit` or a recognizable copy
of `workflow/README.md`. Confirm ownership using source content.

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
3. [Preview and apply installation](README.md#install-in-your-project).
   Inspect every destination and the entry block. Check status, update links
   to the managed directory and [verify adoption](README.md#review-adoption).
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

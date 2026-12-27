# Managed installation reference

Look up what the manager checks, owns and refuses, or repair a managed
installation. To install, switch releases or remove it, use the
[setup guide](README.md).

- What it checks and owns:
  [releases](#release-selection-and-provenance),
  [hosts and templates](#hosts-and-templates), [local roles](#local-roles),
  [local host files](#local-host-files), [GitHub reads](#github-reads) and
  [version changes](#version-changes)
- Repairs: [role conflicts](#role-conflicts), [edited files](#edited-files),
  [interrupted changes](#recover-interrupted-changes),
  [manual uninstall or eject](#manual-uninstall-or-eject) and
  [migration](#migrate-an-existing-installation)

## Release selection and provenance

The manager installs only published stable `vMAJOR.MINOR.PATCH` releases from
`patrickmediodia/workflow-kit`. Each requires a maintainer-approved full
40-character commit SHA from one of these sources:

- the release notes (`Approved-Commit:`)
- an independently approved release record (`--approved-commit`)

A tag alone is insufficient. The manager verifies that the tag resolves to that
SHA, and reads the expected regular files from its Git tree without executing
release code. It stops on conflicting pins, unavailable releases or an
unsupported set of guides.

The manifest records:

- the version, commit and components
- owned paths and their SHA-256 checksums
- marker ownership
- the previous successful selection

## Hosts and templates

[Hosts](README.md#choose-your-hosts) and
[templates](README.md#add-templates) that you do not mention stay as they are
when you change release. The manager adapts paths in templates and roles to
`.workflow-kit/`.

- It never replaces a file that it did not install, even an identical one.
- It never edits project settings, `CLAUDE.md`, CI or trust.
- Outside its own files, it changes only its marked blocks in `AGENTS.md` and,
  under [`--local`](#local-host-files), `.gitignore`.
- It adds permissions only as the separate files of the
  [GitHub reads](#github-reads) setting.

## Local roles

To turn local roles on or off, see
[keep roles out of Git](README.md#keep-roles-out-of-git). To create or refresh
them, see [set up a cloned project](README.md#set-up-a-cloned-project). `init`,
`use`, `upgrade` and `rollback` also refresh them.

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

### Clean up other clones

After someone uninstalls or ejects, Git leaves ignored files in other clones.

1. Pull the change.
2. Look in `.claude/agents/` and `.codex/agents/`, and under
   [`--local`](#local-host-files) also in `.claude/skills/` and
   `.agents/skills/`, for a `.gitignore` that starts with
   `# Created by workflow-kit`.
3. After an uninstall, save any edits, then delete the files it lists.
4. Delete that `.gitignore`.

[cloud]: https://code.claude.com/docs/en/cloud-environments
[worktrees]: https://code.claude.com/docs/en/worktrees

## Local host files

Under [`--local`](README.md#keep-host-files-out-of-git), the rules for
[local roles](#local-roles) apply to the kit's skills too.

### Supported releases

`--local` needs a release newer than v0.4.0. `init`, `use`, `upgrade` and
`rollback` refuse it for earlier ones. To go back to one, run
`workflow-kit use '<tag>' --no-local`, preview and apply.

### Session start

An agent could skip the [start step](../../AGENTS.md#start-of-a-session). To
check, run `workflow-kit status`.

### Prompts and restarts

- Claude Code asks before it runs the command, unless you choose not to be asked
  again in this repository.
- Codex's default sandbox blocks the fetch without asking for approval. If there
  is something to fetch, run `workflow-kit roles --apply` in your own terminal,
  then restart Codex.
- After the first fetch in a clone or worktree, or if a role or skill is missing,
  restart your agent.

### What you trust

Whoever can change `.workflow-kit/manifest.json` on a branch you open chooses the
hosts and release, even an older one, that your agent fetches. They cannot supply
their own text:

- Files come only from the Workflow Kit repository, and the tag, commit and
  checksums must match.
- Only roles, skills and their checksum files are written, never permission
  files.
- A skill may hold only `SKILL.md`, `agents/openai.yaml` and Markdown in
  `assets/`. It may set only its name, its description and whether
  [agents may start it](integrations.md#install-and-invoke-skills). Only
  `write-docs-and-issues` may allow that. It may not run a command while it
  loads. A release with anything else needs a newer command.

`roles` does not check the commit against the release notes' approval, so you
also trust whoever can publish version tags there.

### Limits

- Git keeps tracking files that it already tracks. Add your own new files in the
  host folders with `git add -f`.
- Only project folders are compared. A personal Claude Code skill with the same
  name [wins][skills], so remove old copies from `~/.claude/skills/`.
- In a worktree with the kit's skills, Claude Code lists no other ignored skills
  from the main checkout.
- `eject` keeps the files, and Git then shows them.

[skills]: https://code.claude.com/docs/en/skills

## GitHub reads

`--github-reads` installs the
[GitHub read permissions](../../scripts/permissions/github-reads.md) from the
selected release, as managed files. That guide covers
[turning it on](../../scripts/permissions/github-reads.md#turn-it-on) and
[changing releases, turning it off or leaving](../../scripts/permissions/github-reads.md#change-releases-turn-it-off-or-leave),
which includes rollback, uninstall, eject and older commands.

The manager accepts only the GitHub reads it knows. A release that lists anything
else needs a newer command.

The command stops without changes if:

- the project already has its own file at one of the
  [installed paths](../../scripts/permissions/github-reads.md#installed-files)
- an installed permission file was edited or deleted
- the selected release has no list of reads
- the project uses [`--local`](#local-host-files)

## Version changes

- Rollback fetches and verifies the previous recorded release pin, then makes
  the former current selection the previous one. It needs a previous selection.
- Reapplying an identical selection leaves files and history unchanged, except
  that it refreshes [local roles](#local-roles) and, under `--local`, skills, and
  adds back the kit's lines in `.gitignore` if you deleted them.

To plan and review a change of release, follow the
[Workflow Kit upgrade route](../../workflow/risk.md#workflow-kit-upgrades). With
local roles, first run `workflow-kit roles --apply` in each clone or worktree
used for its checks.

When you change guidance that requires state publication:

- Before switching, reconcile pending publication and follow the
  [cutover procedure](../monitor/README.md#recovery-and-rollback). Use the
  matching reporting tools, preserve state and history, and verify current state
  before dispatch.
- Reassess in-flight review requirements against the adopted risk rules,
  retaining agreed minimum requirements and applicable prior evidence.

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
miss unusual YAML spellings of a Claude Code role's `name`. Check for duplicates,
and for personal, organization and parent-folder roles, yourself. See the
[Codex](../../adapters/codex/README.md#name-conflicts) and
[Claude Code](../../adapters/claude/README.md#name-conflicts) notes.

## Edited files

Release and host changes stop if you edit or delete an installed file or the
marked block in `AGENTS.md`.

1. Run `workflow-kit status` to list every edit.
2. Restore the files, for example from Git.

- To keep a changed role,
  [make it your own](../../adapters/README.md#use-a-different-model-or-instructions).
- Under [`--local`](#local-host-files), changes also stop if the kit's lines in
  `.gitignore` were edited. Restore the block or delete all of it.
- Missing or outdated [local roles](#local-roles) do not stop these changes.

## Recover interrupted changes

This also applies to an interrupted `workflow-kit roles --apply`, in a project or
a Workflow Kit checkout.

The manager keeps its temporary recovery journal in `.workflow-kit.transaction/`
in the project root. Reserve that path for it.

1. Preserve the journal.
2. Confirm that the original process has exited, and stop other project writers.
   POSIX hosts use a directory lock, so that an apply and a recovery cannot run
   at once. On other hosts, prevent concurrent recovery yourself.
3. From the project root, preview.

   ```sh
   workflow-kit recover
   ```

4. Review the preview, repeat with `--apply` and run `workflow-kit status`.

If the interrupted change was not committed, recovery restores the earlier files.
If it was, for example after a cleanup warning, the changes stay applied and
recovery only finishes the cleanup.

If the preview reports `Local edits prevent recovery`:

1. Preserve the journal and current files.
2. Compare snapshots, expected results and current state, then reconcile local
   edits before you retry. Use project history or your backup if needed.
3. Review the restored files before you resume.

## Manual uninstall or eject

Use this if [automatic exit](README.md#remove-or-eject-the-managed-installation)
is blocked.

1. Save a project snapshot.
2. Reconcile the marker and local edits by hand.
3. Check manifest paths against the
   [installation layout](README.md#what-gets-installed). Verify ownership,
   including external templates and roles, against the recorded SHA-256
   checksums. If the manifest is missing or unreliable, establish ownership from
   a reviewed snapshot before you delete anything.
4. Uninstall or eject:
   - **Uninstall.** Remove only unchanged owned files and the exact marked root
     block, including the added newline if marker `separator` is true. Remove the
     root entry only if `root_created` is true and the entry becomes empty. Keep
     modified and unknown files.
   - **Eject.** Keep the installed guidance, license and integrations. Remove the
     marker delimiters and retain the ordinary link.
5. Under [`--local`](#local-host-files), also remove the lines in `.gitignore`
   from `# workflow-kit:start` to `# workflow-kit:end`.
6. Remove the manifest after you reconcile the paths. Remove only empty kit
   directories.
7. Verify that the remaining guidance and integrations resolve, review the
   changes and record the exit.

## Migrate an existing installation

`init` stops while the project has `LICENSE.workflow-kit` or a recognizable copy
of `workflow/README.md`. Confirm ownership using source content.

1. Record the prior revision and components. Back up all project files,
   including uncommitted and untracked work, outside the project. Compare
   adopted files with the [standalone file list](standalone.md#default-files)
   and optional components at the verified prior revision.
2. Retire confirmed exact copies from the entry, guide, separate license and
   selected integrations. Separate shared and local instructions in a customized
   `AGENTS.md`. Keep local additions from modified files in project-owned paths
   and update links. Preserve local rules, approvals, license notices, settings
   and permissions. Resolve conflicting managed destinations or leave those
   components unmanaged.
3. [Preview and apply installation](README.md#install-in-your-project). Inspect
   every destination and the entry block. Check status, update links to the
   managed directory and [verify adoption](README.md#review-adoption). Confirm
   matching reporting tools and reconcile existing work as described under
   [version changes](#version-changes).
4. Review the diff against the snapshot with the maintainer. Record both
   revisions and reconciled paths.

To reverse a migration:

1. Compare the snapshot with current files and preserve later local edits.
2. Restore the prior guidance, integrations, entry and references from the
   snapshot, removing only reviewed managed additions.
3. Recheck local policy, license and workflow routes before you record the
   reversal.

The manager's `rollback` restores only a previous managed selection.

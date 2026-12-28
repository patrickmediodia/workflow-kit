# Managed installation reference

Look up what the manager checks, owns and refuses, or repair a managed
installation. To install, switch releases or remove it, use the
[setup guide](README.md).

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

The manager adapts paths in [template](README.md#add-templates) and
[role](README.md#choose-your-hosts) files to `.workflow-kit/`.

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
  kit's roles and itself. Do not edit or delete any of them. Where one is
  missing, outdated roles there count as edited, and you must delete them before
  you can refresh.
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
2. Find each `.gitignore` that starts with `# Created by workflow-kit` in
   `.claude/agents/` and `.codex/agents/`, and under
   [`--local`](#local-host-files) also in `.claude/skills/` and
   `.agents/skills/`.
3. After an uninstall, save any edits, then delete the files that each one lists.
4. Delete each of those `.gitignore` files.

[cloud]: https://code.claude.com/docs/en/cloud-environments
[worktrees]: https://code.claude.com/docs/en/worktrees

## Local host files

Under [`--local`](README.md#keep-host-files-out-of-git), the rules for
[local roles](#local-roles) apply to the kit's skills too.

### Supported releases

`init`, `use`, `upgrade` and `rollback` refuse `--local` for v0.4.0 and earlier.
To go back to one of those, run `workflow-kit use '<tag>' --no-local`, preview
and apply.

### Session start

An agent could skip the
[step that fetches roles and skills](../../AGENTS.md#start-of-a-session). To
check, run `workflow-kit status`, which lists missing and outdated ones.

### Prompts and restarts

- Claude Code asks before it runs `workflow-kit roles --apply`, unless you choose
  not to be asked again in this repository.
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
- The manager looks for conflicts only in the project's folders. A personal
  Claude Code skill with the same name [wins][skills], so remove old copies from
  `~/.claude/skills/`.
- In a worktree with the kit's skills, Claude Code lists no other ignored skills
  from the main checkout.
- `eject` keeps the files, and Git then shows them.

[skills]: https://code.claude.com/docs/en/skills

## GitHub reads

`--github-reads` installs the
[GitHub read permissions](../../scripts/permissions/github-reads.md) from the
selected release, as managed files. For rollback, uninstall, eject and older
commands, see
[change releases, turn it off or leave](../../scripts/permissions/github-reads.md#change-releases-turn-it-off-or-leave).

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

- Before switching, reconcile pending publication and follow "Recovery and
  rollback" in the [monitor guide](README.md#required-state-publication). Use the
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
2. Save the edits that you want to keep. To keep a changed role, copy it to
   [a role with a new file name and `name`](../../adapters/README.md#use-a-different-model-or-instructions).
3. Restore the files, for example from Git.

- Under [`--local`](#local-host-files), changes also stop if the kit's lines in
  `.gitignore` were edited. Restore those lines, or delete all of them.
- Missing or outdated [local roles](#local-roles) do not stop these changes.

## Recover interrupted changes

This also applies to an interrupted `workflow-kit roles --apply`, in a project or
a Workflow Kit checkout.

The manager creates `.workflow-kit.transaction/` in the project root as a
temporary recovery journal. Do not use that path for anything else.

1. Preserve the journal.
2. Confirm that the original process has exited, and stop other project writers.
   On POSIX systems, such as Linux and macOS, a directory lock stops an apply and
   a recovery from running at once. On other systems, do not run them at the
   same time.
3. From the project root, preview.

   ```sh
   workflow-kit recover
   ```

4. Review the preview, repeat with `--apply` and run `workflow-kit status`.

If the interrupted change was not committed, recovery restores the earlier files.
If it was, for example after a cleanup warning, the changes stay applied and
recovery only finishes the cleanup.

If the preview reports `Local edits prevent recovery`, the file that it names
matches neither version in the journal:

1. Preserve the journal and current files.
2. Save a copy of that file, with your edits, outside
   `.workflow-kit.transaction/`.
3. Find the file's `path` in `.workflow-kit.transaction/journal.json`. Do not
   edit the journal.
4. Make the file match the `before` or `after` entry there:
   - If an entry is `null`, that version has no file. Move the file elsewhere.
   - Otherwise, give the file the content in `data`, which is base64, and the
     permissions in `mode`, a decimal number (420 means `644`). Your project
     history or backup may hold the `before` version.
5. Preview again. Each run names one file.
6. After recovery, review the restored files and reconcile your saved edits
   before you resume.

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
     two `workflow-kit` comment lines around the link, and keep the link.
5. Delete each `.gitignore` that starts with `# Created by workflow-kit` in
   `.claude/agents/`, `.codex/agents/`, `.claude/skills/` and `.agents/skills/`.
   If you added rules to one, move them to another `.gitignore` before you delete
   it. For an uninstall, keep an edited one instead. Under
   [`--local`](#local-host-files), also remove the lines in the root `.gitignore`
   from `# workflow-kit:start` to `# workflow-kit:end`.
6. Remove the manifest after you reconcile the paths. Remove only empty kit
   directories.
7. Verify that the remaining guidance and integrations resolve, review the
   changes and record the exit.

## Migrate an existing installation

`init` stops while the project has `LICENSE.workflow-kit`, or a
`workflow/README.md` that looks like the kit's.

Throughout, preserve local rules, approvals, license notices, settings and
permissions.

1. Record the prior revision and components.
2. Save a snapshot of all project files, including uncommitted and untracked
   work, outside the project.
3. Compare the copied files with the [default files](standalone.md#default-files)
   and any optional components at the verified prior revision.
4. Remove the exact copies that you confirmed, from the entry, the guide, the
   separate license and the selected integrations.
5. In a customized `AGENTS.md`, separate the kit's instructions from your own.
6. Keep your additions from modified files, in paths that your project owns, and
   update links.
7. If one of your files is where the manager would install a file, resolve the
   conflict, or do not let the manager install that component.
8. [Preview and apply installation](README.md#install-in-your-project).
9. Inspect every destination and the entry block, and check
   `workflow-kit status`.
10. Update links to `.workflow-kit/`, and
    [verify adoption](README.md#review-adoption).
11. Check that your reporting tools match the new guidance, and reconcile
    existing work, as under [version changes](#version-changes).
12. Review the diff against the snapshot with the maintainer. Record both
    revisions and the reconciled paths.

To reverse a migration:

1. Compare the snapshot with current files and preserve later local edits.
2. Restore the prior guidance, integrations, entry and references from the
   snapshot, removing only reviewed managed additions.
3. Recheck local policy, license and workflow routes before you record the
   reversal.

The manager's `rollback` restores only a previous managed selection.

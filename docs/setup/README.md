# Set up Workflow Kit

- [Cloned projects](#set-up-a-cloned-project) may need their worker roles and
  skills fetched.
- [Managed releases](#manage-published-releases) pin a release per project
  and provide commands to upgrade, downgrade, roll back or remove it.
- [Standalone installation](#quick-start) copies guidance from a verified
  local source and leaves version management to you.

Commit either installation so contributors can read the guidance offline.
Prepare [required state publication](#required-state-publication) before
dispatching workers.

## Set up a cloned project

The guidance comes with the clone. Worker roles do too, unless the project
[keeps them out of Git](#keep-roles-out-of-git). You can work
[without the roles](../../adapters/README.md#roles), or create your own copies.
If the project uses [`--local`](#keep-host-files-out-of-git), your agent fetches
its roles and skills when a session starts, and these steps do the same by hand.
Codex's default sandbox blocks that fetch, so Codex users follow them, then
restart Codex:

1. [Install the command](#manage-published-releases), or
   [update it](#update-the-command).
2. From the project root, preview the roles, then create them.

   ```sh
   workflow-kit roles
   workflow-kit roles --apply
   ```

After you pull, switch branches or add a worktree, `workflow-kit status` tells
you if you need to run this again. See [local roles](manager.md#local-roles)
for worktrees, CI and cloud sessions.

This guide is not copied into projects, so maintainers should link to this
section from their README.

## Manage published releases

Requires Git, uv, Python 3.14.x and GitHub access. Obtain a verified
checkout or [source archive](standalone.md#download-and-check-the-archive)
containing the manager outside your project. Install the command once.

```sh
uv tool install --python 3.14 "/path/to/verified/kit"
workflow-kit --version
workflow-kit versions
```

### Update the command

Get the newer verified source and reinstall.

```sh
uv tool install --reinstall --python 3.14 "/path/to/verified/kit"
```

### Fix a version mismatch

The command may be older or newer than the project or release if it reports one
of these messages:

- `Invalid component selection.`
- `Manifest ownership does not match selected files.`
- `Unsupported destination: …`, from `workflow-kit recover`
- `Unsupported workflow documentation layout.`

Find out which version of the command installed or last changed the project, for
example from whoever did it. Compare the source revisions too, because different
builds can report the same `--version`.

- **Your command is older.** [Update it](#update-the-command), then repeat what
  you were doing.
- **Your command is newer than the project.** Updating again does not help.
  Get the verified source of the version that installed or last changed the
  project, and [reinstall from it](#update-the-command). Keep that version for
  this project.
- **Your command is newer than the release.** Choose a newer release, or use a
  version of the command that supports that one.
- **The versions match.** The manifest or recovery journal may have been edited.
  Restore the manifest, for example from Git. For the journal, see
  [recovery](manager.md#recover-interrupted-changes).

### Install in your project

Before installing, [migrate any copied guidance](manager.md#migrate-an-existing-installation).
A new install requires `.workflow-kit/` to be absent. Reconcile any existing
unmanaged directory, even if empty.

From the project root, preview the latest stable release with worker roles for
the hosts you use. Leave out `--host` to install the guidance alone.

```sh
workflow-kit init --host codex claude
```

Review the paths, version and SHA. **Every command that changes files only
previews until you repeat it with `--apply`.**

```sh
workflow-kit init --host codex claude --apply
workflow-kit status
```

To choose a release, or to apply exactly the one you previewed, name its tag and
approved SHA. The SHA is required when the release notes have no
`Approved-Commit:` field. See
[release verification](manager.md#release-selection-and-provenance).

```sh
workflow-kit init --version '<tag>' --approved-commit '<approved full commit SHA>' --host codex claude
```

Use literal paths with symlink-free ancestors and keep the project stable
between preview and apply. For another project, add `--project "/path/to/project"`.

The default install puts `AGENTS.md`, `LICENSE`, `manifest.json` and a
`workflow/` folder with the guides under `.workflow-kit/`. Your root `AGENTS.md`
keeps local instructions and gains this link.

```markdown
<!-- workflow-kit:start -->
Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md).
<!-- workflow-kit:end -->
```

Commit the installed files, including the manifest and any roles that Git does
not ignore. Add local instructions outside the marked block.

If you use Claude Code and the project has a `CLAUDE.md`,
[import `AGENTS.md`](../../adapters/claude/README.md#load-agentsmd) so that Claude
Code reads your own instructions there.

### Choose your hosts

`--host` works with `init`, `use` and `upgrade`. It installs the
release's [worker roles](../../adapters/README.md) for each host you name.

| Host | Location |
| --- | --- |
| [`codex`](../../adapters/codex/README.md) | `.codex/agents/` |
| [`claude`](../../adapters/claude/README.md) | `.claude/agents/`, `.claude/rules/workflow-kit.md` |

**The list replaces your current hosts.** Name every host you want to keep.
Without `--host`, your hosts stay as they are.

| To do this | Preview with |
| --- | --- |
| Add Claude Code to a Codex project | `workflow-kit use --host codex claude` |
| Keep only Claude Code | `workflow-kit use --host claude` |
| Remove all roles | `workflow-kit use --host none` |
| Change the release and hosts together | `workflow-kit use '<tag>' --host claude` |

`use` without a tag keeps the installed release. Put a tag before `--host`, not
after it. If a role already exists, see
[role conflicts](manager.md#role-conflicts).

### Keep roles out of Git

With `--local-roles`, Git ignores the roles and each person
[creates their own copies](#set-up-a-cloned-project). Keep committing the other
installed files, including `.claude/rules/workflow-kit.md`.

For a new installation, add `--local-roles` to `init`. To switch a project that
already commits its roles:

1. Ask everyone to [update the command](#update-the-command) and to move any
   edits to [a role with a new name](../../adapters/README.md#use-a-different-model-or-instructions).
2. Preview with `workflow-kit use --local-roles`, then repeat with `--apply`.
3. From the project root, list the ignored files that Git still tracks.

   ```sh
   git ls-files -ci --exclude-standard -- .claude/agents .codex/agents
   ```

4. If the list shows only the kit's roles, stop tracking them. This keeps the
   files on disk.

   ```sh
   git ls-files -ciz --exclude-standard -- .claude/agents .codex/agents |
     xargs -0 git rm --cached --
   ```

5. Commit the result. When others pull it, Git deletes their copies, and they
   run `workflow-kit roles --apply`.

To commit the roles again:

1. Ask others to move their edits first, because Git can overwrite ignored files
   without warning.
2. Preview with `workflow-kit use --no-local-roles`, then repeat with `--apply`.
3. Commit the manifest and roles. After pulling, others run
   `workflow-kit roles --apply` to clean up.

### Keep host files out of Git

With `--local`, Git ignores `.claude/`, `.codex/` and `.agents/`. You commit
`.workflow-kit/`, which shows that the kit is installed, the link in `AGENTS.md`
and these lines in `.gitignore`:

```gitignore
# workflow-kit:start
/.claude/
/.codex/
/.agents/
# workflow-kit:end
```

The manager installs the worker roles and all of the release's
[skills](integrations.md#install-and-invoke-skills) for the hosts you name. When
a session starts, the agent runs `workflow-kit roles --apply` without asking, to
fetch what a clone or worktree lacks. Codex's default sandbox blocks this, so
Codex users run that command in their own terminal, then restart Codex.
After the first fetch in a new clone or worktree, restart your agent, because it
may not offer the new roles and skills until then.
`--local` includes `--local-roles`, and cannot be used with `--github-reads`.

v0.4.0 and earlier do not support `--local`. Choose a newer release.

Before you turn it on:

- Read [what a session fetches](manager.md#local-host-files), its prompts and
  its limits.
- Ask everyone to [update the command](#update-the-command). An older one cannot
  read the project, and takes a `--local` option to mean `--local-roles`.

For a new installation, preview, then repeat with `--apply` and commit.

```sh
workflow-kit init --host codex claude --local
```

If the preview says that Claude Code may not load `AGENTS.md`,
[add the import](../../adapters/claude/README.md#load-agentsmd). Without it,
Claude Code sessions do not reach the step that fetches the files.

To switch a project that already uses the kit:

1. Ask everyone to move any role edits to
   [a role with a new name](../../adapters/README.md#use-a-different-model-or-instructions),
   and to move or remove kit skills that they copied by hand. If Git tracks such
   a skill, commit its removal.
2. Preview with `workflow-kit use '<tag>' --local`, naming a release newer than
   v0.4.0, then repeat with `--apply`. If the project allows
   [GitHub reads](#allow-github-reads), add `--no-github-reads`.
3. If Git tracks roles, stop tracking them with steps 3 and 4 under
   [keep roles out of Git](#keep-roles-out-of-git).
4. Commit the result. When others pull it, Git deletes their copies of the
   roles, and their next session fetches them. Codex users
   [fetch them by hand](#set-up-a-cloned-project).

To switch back:

1. Ask others to move their edits first, because Git can overwrite ignored files
   without warning.
2. Preview with `workflow-kit use --no-local`, then repeat with `--apply`. It
   removes the kit's skills. Add `--local-roles` to keep only the roles out of
   Git.
3. Commit the manifest, `.gitignore` and the kit files that Git now shows: its
   roles in `.claude/agents/` and `.codex/agents/`, and
   `.claude/rules/workflow-kit.md`. Leave out your own files, such as
   `.claude/settings.local.json`. After pulling, others run
   `workflow-kit roles --apply` to clean up.

To go back to a command that does not know `--local`, uninstall with this one
and commit. Others pull that and
[clean up their ignored files](manager.md#local-roles) as after any uninstall.
Then install again with the older command.

### Add templates

| Flag | Installed files |
| --- | --- |
| `--templates` | Worker templates in `.workflow-kit/workflow/templates/` |
| `--github` | Issue and pull request templates in `.github/` |

Use these with `init`, `use` or `upgrade`. Templates stay installed until you
remove them with `--no-templates` or `--no-github`.

### Allow GitHub reads

`--github-reads` lets the selected hosts run listed
[GitHub CLI reads](../../scripts/permissions/github-reads.md) without asking. It is
off by default. Read the
[risks](../../scripts/permissions/github-reads.md#review-before-turning-it-on)
first, and ask everyone to [update the command](#update-the-command), because an
older one cannot read the project afterwards.

```sh
workflow-kit use --github-reads
```

It works with `init`, `use` and `upgrade`. Without it, the current choice stays.
Turn it off with `--no-github-reads`.

### Switch releases or roll back

| Command | Action |
| --- | --- |
| `workflow-kit status` | Show the installed release, hosts, choices and local edits offline. Add `--check` to look for updates. |
| `workflow-kit roles` | Create or refresh the worker roles of the installed release, and its skills under `--local` |
| `workflow-kit upgrade` | Select the highest newer stable release |
| `workflow-kit use '<tag>'` | Select a specific release in either direction |
| `workflow-kit rollback` | Restore the previous release with its own hosts, templates, local files and GitHub reads choices |

Before switching, reconcile [local edits](manager.md#edited-files) and see
[version changes](manager.md#version-changes). To apply exactly the
release you previewed, use
`workflow-kit use '<tag>' --approved-commit '<SHA>' --apply` with the same host,
template, local roles and GitHub reads options.

### Remove or eject the managed installation

Both commands work offline.

| Command | Result |
| --- | --- |
| `workflow-kit uninstall` | Remove the manifest, unchanged managed files and marked root link. Preserve and report modified files. |
| `workflow-kit eject` | Keep the guidance, license and integrations as editable project files. Remove the manifest and marker delimiters, leaving the link. |

- Exit requires an intact root marker. Eject also requires all managed files.
  See [manual exits](manager.md#manual-uninstall-or-eject).
- Uninstall preserves pre-existing and unknown content, deleting the root entry
  only if the manager created it and it becomes empty.
- Review retained files and repair dangling links.

If interrupted, follow [recovery](manager.md#recover-interrupted-changes).

## Quick start

For standalone installation, [verify the source](standalone.md#download-and-check-the-archive)
and keep it outside the project. With Python 3.14.x, preview the
[default files](standalone.md#default-files) and any optional templates.

```sh
python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github
```

Review the selection, then repeat with `--apply`. The installer runs offline
without Git. Omit either flag to skip its templates. Worker roles
[come from the manager](#choose-your-hosts). See
[conflict handling](standalone.md#adopt-selected-files),
[manual adoption](standalone.md#manual-adoption) or
[standalone upgrades and rollback](standalone.md#upgrade-or-roll-back).

## Required state publication

Every run that dispatches a worker requires the Linux reporting writer. The
terminal viewer is optional.

- Before any dispatch, prepare the writer with the [monitor guide](../monitor/README.md)
  and confirm readiness. Run it from a verified checkout or extracted archive
  that is outside your project and matches the approved guidance revision.
- Keep orchestration pending if publication cannot be verified.
- When adopting publication or switching revisions, reconcile existing work and
  follow the [recovery and rollback procedure](../monitor/README.md#recovery-and-rollback).

## Customize the project entry

In `AGENTS.md`:

- Add project context, development and verification commands, constraints and
  documentation links.
- Preserve stricter local rules, approvals and checks.
- For a standalone install, merge the existing entry by hand, retaining
  workflow, worker separation, approval and reflection routes.

Contributor-only Workflow Kit checks apply to Workflow Kit itself.

See the [example entry](examples.md#example-project-entry).
For Python projects, run the
[required checks](../../workflow/implementation.md#python) locally and in blocking
CI.

## Review adoption

Check that:

- The orchestrator follows the workflow index for new, resumed and exceptional
  assignments.
- Each brief names the worker's required reading, and workers follow their
  briefs.
- The orchestrator and workers all honor worker and approval rules.
- Approval of existing work is recorded before publication.
- The host can publish and verify every assignment and handoff with the viewer
  closed. Try the
  [offline delegation exercise](examples.md#check-assignment-exchanges-offline).
- The repository uses the
  [recommended GitHub settings](github-settings.md), or the owner has
  accepted the gaps. Without them, GitHub allows merging when CI fails. The
  manager does not change repository settings.
- Required jobs run on every pull request, because GitHub accepts a skipped job
  as passing.
- For [feature branches](../../workflow/publication.md#feature-branches), a
  `feature/*` ruleset requires pull requests and the same CI checks, allows
  merge commits and turns on "Do not require status checks on creation", so that
  the branch can be created. CI runs on pull requests to them, so any `branches`
  filter includes `feature/**`.

Inspect the new files and, in Git projects, the status and diff. Record the
revision, selections, adaptations, conflicts and outstanding checks in the
work record. Review and commit through your project's process.

## Optional integrations

Install [worker roles](../../adapters/README.md) and
[GitHub read permissions](#allow-github-reads) with the manager. Set up
[other permissions](integrations.md#optional-permissions), the
[acceptance-verification skill](integrations.md#optional-acceptance-verification-skill),
[review skills](integrations.md#optional-review-skills),
[drive-to-completion skill](integrations.md#optional-drive-to-completion-skill)
and [pause and resume skills](integrations.md#optional-pause-and-resume-skills)
by hand from the same verified kit revision, unless the project uses
[`--local`](#keep-host-files-out-of-git), which installs the skills.

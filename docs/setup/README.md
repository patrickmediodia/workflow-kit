# Set up Workflow Kit

| I want to... | Go to |
| --- | --- |
| Install it in a project | [Install the command](#install-the-command), then [install in your project](#install-in-your-project) |
| Join a project that already has it | [Set up a cloned project](#set-up-a-cloned-project) |
| Change hosts, templates or what Git tracks, or allow GitHub reads | [Change hosts or options](#change-hosts-or-options) |
| Upgrade, downgrade or roll back | [Switch releases or roll back](#switch-releases-or-roll-back) |
| Remove it, or keep the files without the manager | [Remove or eject](#remove-or-eject-the-managed-installation) |
| Install without the manager | [Install without the manager](#install-without-the-manager) |
| Fix a message about versions | [Fix a version mismatch](#fix-a-version-mismatch) |

The manager, `workflow-kit`, installs, switches and removes releases. Without
it, you manage versions yourself.

<a name="manage-published-releases"></a>

## Install the command

You need Git, uv, Python 3.14.x and GitHub access.

1. Record the approved full commit SHA of the release that you want, usually the
   latest. It is on the `Approved-Commit:` line of its notes on
   [GitHub Releases](https://github.com/patrickmediodia/workflow-kit/releases),
   or a maintainer gives it to you. If you have neither, stop.
2. Make a verified checkout in a new folder outside your project.

   ```sh
   git clone https://github.com/patrickmediodia/workflow-kit.git "/path/to/verified/kit" &&
     git -C "/path/to/verified/kit" checkout --detach '<approved full commit SHA>' &&
     git -C "/path/to/verified/kit" rev-parse HEAD
   ```

   The last line must be the approved SHA. If it differs or a command fails,
   stop. To use a ZIP instead,
   [download and check it](standalone.md#download-and-check-the-archive).
3. Install the command, once.

   ```sh
   uv tool install --python 3.14 "/path/to/verified/kit"
   ```

4. Check it and list the releases.

   ```sh
   workflow-kit --version
   workflow-kit versions
   ```

### Update the command

Get your chosen release's verified source, as in steps 1 and 2, then reinstall
from it.

```sh
uv tool install --reinstall --python 3.14 "/path/to/verified/kit"
```

## Install in your project

**Every command that changes project files only previews until you repeat it
with `--apply`.**

Use literal paths with symlink-free ancestors. For a project other than the
current directory, add `--project "/path/to/project"`.

1. If the project has copied guidance,
   [migrate it](manager.md#migrate-an-existing-installation) first. A new install
   requires `.workflow-kit/` to be absent. If you have one that the manager did
   not create, even an empty one, move it elsewhere with its contents.
2. From the project root, preview the latest stable release with worker roles.
   After `--host`, name only the hosts you use, or leave it out to install the
   guidance alone. To add other options now, see
   [change hosts or options](#change-hosts-or-options).

   ```sh
   workflow-kit init --host codex claude
   ```

3. Review the paths, version and SHA. Keep the project stable until you apply.
4. Apply, then check the result.

   ```sh
   workflow-kit init --host codex claude --apply
   workflow-kit status
   ```

5. If you use Claude Code and the project has a `CLAUDE.md`, `.claude/CLAUDE.md`
   or `CLAUDE.local.md`,
   [import `AGENTS.md`](../../adapters/claude/README.md#load-agentsmd), so that
   Claude Code reads it.
6. [Customize the project entry](#customize-the-project-entry).
7. Before you dispatch any worker, prepare
   [required state publication](#required-state-publication).
8. If you installed roles, check them for each host:
   [Claude Code](../../adapters/claude/README.md#check-the-roles),
   [Codex](../../adapters/codex/README.md#check-the-roles).
9. [Review the adoption](#review-adoption), which ends with the commit.

### Choose a release

To choose a release, or to apply exactly the one you previewed, name its tag and
approved SHA.

- Pass `--approved-commit` only a SHA that a maintainer approved, also to
  preview. A tag is not approval. In the release notes, only `Approved-Commit:`
  is. If you have no approved SHA, stop.
- The option is required when the release notes have no `Approved-Commit:` field.

See [release verification](manager.md#release-selection-and-provenance).

```sh
workflow-kit init --version '<tag>' --approved-commit '<approved full commit SHA>' --host codex claude
```

Repeat it with `--apply`.

### What gets installed

The default install puts `AGENTS.md`, `LICENSE`, `manifest.json` and a
`workflow/` folder with the guides under `.workflow-kit/`. Your root `AGENTS.md`
keeps your local instructions and gains this block. Add your own instructions
outside it.

```markdown
<!-- workflow-kit:start -->
Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md).
<!-- workflow-kit:end -->
```

## Customize the project entry

In `AGENTS.md`:

- Add project context, development and verification commands, constraints and
  documentation links. See the [example entry](examples.md#example-project-entry).
- Preserve stricter local rules, approvals and checks.
- For a standalone install, merge the existing entry by hand, and retain the
  workflow, worker separation, approval and reflection routes.

For Python projects, run the
[required checks](../../workflow/implementation.md#python) locally and in
blocking CI. Workflow Kit's own contributor guidance and CI are not for your
project.

## Required state publication

Every run that dispatches a worker requires the Linux reporting writer. The
terminal viewer is optional.

- Before any dispatch, prepare the writer and confirm that it is ready. Follow
  the monitor guide in a verified checkout or extracted archive that is outside
  your project and matches the approved guidance revision, and run the writer
  from there. The guide is `docs/monitor/README.md`, or `docs/monitor.md` in
  v0.4.0 and earlier.
- Keep orchestration pending if publication cannot be verified.
- When you adopt publication or switch revisions, reconcile existing work and
  follow "Recovery and rollback" in that guide.

## Review adoption

Some checks need a real run, CI or GitHub. Record any that you cannot do yet as
outstanding.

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
  [recommended GitHub settings](github-settings.md), or the owner has accepted
  the gaps. Without them, GitHub allows merging when CI fails. The manager does
  not change repository settings.
- Required jobs run on every pull request, because GitHub accepts a skipped job
  as passing.
- For [feature branches](../../workflow/publication.md#feature-branches):
  - A `feature/*` ruleset requires pull requests and the same CI checks, allows
    merge commits and turns on "Do not require status checks on creation", so
    that the branch can be created.
  - CI runs on pull requests to them, so any `branches` filter includes
    `feature/**`.
  - To
    [build on a waiting milestone](../../workflow/publication.md#build-on-a-waiting-milestone),
    the default branch must also allow merge commits.

Then:

1. Inspect the new files and, in Git projects, the status and diff.
2. Record the revision, selections, adaptations, conflicts and outstanding
   checks in the work record.
3. Review and commit through your project's process. Commit the installed files,
   including any manifest and any roles that Git does not ignore, so that
   contributors can read the guidance offline. If the folder is not a Git
   repository, run `git init` first.

## Set up a cloned project

Committed guidance and roles come with the clone. Follow these steps only if the
project [keeps roles out of Git](#keep-roles-out-of-git) or uses
[`--local`](#keep-host-files-out-of-git). You can also work
[without the roles](../../adapters/README.md#roles).

1. [Install the command](#install-the-command), or
   [update it](#update-the-command).
2. From the project root, preview the roles, then create them. Under `--local`,
   this creates the skills too.

   ```sh
   workflow-kit roles
   workflow-kit roles --apply
   ```

3. Restart your agent.

With `--local`, your agent runs `workflow-kit roles --apply` itself at session
start. Codex users run step 2's commands by hand, because of
[Codex's sandbox](manager.md#prompts-and-restarts).

After you pull, switch branches or add a worktree, `workflow-kit status` tells
you if you need to run `workflow-kit roles --apply` again. For worktrees, CI and
cloud sessions, see [local roles](manager.md#local-roles).

This guide is not copied into projects, so maintainers should link to this
section from their README.

## Change hosts or options

Add these options to `init` for a new installation, or to `use` or `upgrade`
later. Without an option, the current choice stays. Preview, repeat with
`--apply`, then commit.

### Choose your hosts

`--host` installs the release's [worker roles](../../adapters/README.md) for each
host you name.

| Host | Location |
| --- | --- |
| [`codex`](../../adapters/codex/README.md) | `.codex/agents/` |
| [`claude`](../../adapters/claude/README.md) | `.claude/agents/`, `.claude/rules/workflow-kit.md` |

**The list replaces your current hosts.** Name every host you want to keep.

| To do this | Preview with |
| --- | --- |
| Add Claude Code to a Codex project | `workflow-kit use --host codex claude` |
| Keep only Claude Code | `workflow-kit use --host claude` |
| Remove all roles | `workflow-kit use --host none` |
| Change the release and hosts together | `workflow-kit use '<tag>' --host claude` |

`use` without a tag keeps the installed release. Put a tag before `--host`, not
after it. If your project already has a role with a kit role's name or path, see
[role conflicts](manager.md#role-conflicts).

### Keep roles out of Git

With `--local-roles`, Git ignores the roles and each person
[creates their own copies](#set-up-a-cloned-project). Keep committing the other
installed files, including `.claude/rules/workflow-kit.md`.

For a new installation, add `--local-roles` to `init`.

To switch a project that already commits its roles:

1. Ask everyone to [update the command](#update-the-command) and to move any
   edits to [a role with a new name](../../adapters/README.md#use-a-different-model-or-instructions).
2. Preview with `workflow-kit use --local-roles`, then repeat with `--apply`.
3. From the project root, list the ignored files that Git still tracks.

   ```sh
   git ls-files -ci --exclude-standard -- .claude/agents .codex/agents
   ```

4. If the list is empty, skip this step. If it shows only the
   [kit's roles](../../adapters/README.md#roles), stop tracking them. This keeps
   the files on disk.

   ```sh
   git ls-files -ciz --exclude-standard -- .claude/agents .codex/agents |
     xargs -0 git rm --cached --
   ```

   If it also shows other files, run `git rm --cached -- '<path>'` for each kit
   role only.

5. Commit the result. When others pull it, Git deletes their copies, and they
   run `workflow-kit roles --apply`.

To commit the roles again:

1. Ask others to move their edits first, because Git can overwrite ignored files
   without warning.
2. Preview with `workflow-kit use --no-local-roles`, then repeat with `--apply`.
3. Commit the manifest and roles. After pulling, others run
   `workflow-kit roles --apply` to clean up.

### Keep host files out of Git

With `--local`, Git ignores the host folders, `.claude/`, `.codex/` and
`.agents/`, and
[each session fetches](../../AGENTS.md#start-of-a-session) the worker roles and
[skills](integrations.md#install-and-invoke-skills) for your hosts. It includes
`--local-roles` and cannot be used with `--github-reads`. You commit
`.workflow-kit/`, `AGENTS.md` and `.gitignore`.

Before you turn it on:

- Check that `workflow-kit versions` lists a release newer than v0.4.0.
  [Without one](manager.md#supported-releases), you cannot use `--local`.
- Read [what you trust](manager.md#what-you-trust),
  [prompts](manager.md#prompts-and-restarts) and [limits](manager.md#limits).
- Have everyone [update the command](#update-the-command). An older one cannot
  read the project, and takes `--local` to mean `--local-roles`.

If a preview says that Claude Code may not load `AGENTS.md`,
[add the import](../../adapters/claude/README.md#load-agentsmd), or Claude Code
sessions will not fetch anything.

For a new installation, preview, repeat with `--apply` and commit:

```sh
workflow-kit init --host codex claude --local
```

To switch a project that already uses the kit:

1. Have everyone move role edits to
   [a role with a new name](../../adapters/README.md#use-a-different-model-or-instructions),
   and move or remove hand-copied kit skills. Commit the removal of tracked ones.
2. Preview and apply `workflow-kit use '<tag>' --local`. If the project allows
   [GitHub reads](#allow-github-reads), add `--no-github-reads`.
3. List the ignored agent files that Git still tracks.

   ```sh
   git ls-files -ci --exclude-standard -- .claude/agents .codex/agents
   ```

4. Stop tracking only the [kit roles](../../adapters/README.md#roles) in that
   list with `git rm --cached -- '<path>'`. The files stay on disk, and your own
   stay tracked.
5. Commit. When others pull, Git deletes their copies of the roles, and their
   next session fetches them
   ([Codex users by hand](#set-up-a-cloned-project)).

To switch back:

1. Have others save any edits to kit roles and skills elsewhere. Git can
   overwrite ignored files without warning.
2. Preview and apply `workflow-kit use --no-local`, which removes the kit's
   skills. To keep the roles out of Git, add `--local-roles`.
3. Commit the manifest, `.gitignore` and the kit files that Git now shows: roles
   in `.claude/agents/` and `.codex/agents/`, and
   `.claude/rules/workflow-kit.md`. Leave out your own, such as
   `.claude/settings.local.json`.
4. Have others pull, then run `workflow-kit roles --apply` to clean up.

To go back to a command that does not know `--local`:

1. Run `workflow-kit uninstall` with your current command, preview and apply,
   then commit.
2. Have others pull and
   [clean up their ignored files](manager.md#clean-up-other-clones).
3. Install again with the older command.

### Add templates

| Flag | Installed files |
| --- | --- |
| `--templates` | Worker templates in `.workflow-kit/workflow/templates/` |
| `--github` | Issue and pull request templates in `.github/` |

Templates stay installed until you remove them with `--no-templates` or
`--no-github`.

### Allow GitHub reads

`--github-reads` lets the selected hosts run listed GitHub CLI reads without
asking. It is off by default. It needs a release newer than v0.4.0, so check
`workflow-kit versions` first.

Read the
[risks](../../scripts/permissions/github-reads.md#review-before-turning-it-on),
then [turn it on](../../scripts/permissions/github-reads.md#turn-it-on). To stop,
[turn it off](../../scripts/permissions/github-reads.md#turn-it-off).

## Switch releases or roll back

1. Run `workflow-kit status`, and reconcile any
   [local edits](manager.md#edited-files).
2. Read [version changes](manager.md#version-changes) for what to plan, review
   and check.
3. Preview with one of the commands below, then repeat it with `--apply`.

| Command | Action |
| --- | --- |
| `workflow-kit upgrade` | Select the highest newer stable release |
| `workflow-kit use '<tag>'` | Select a specific release in either direction |
| `workflow-kit rollback` | Restore the previous release, hosts and options |

To apply exactly the release you previewed, add its [approved SHA](#choose-a-release):
`workflow-kit use '<tag>' --approved-commit '<SHA>' --apply`, with the same
options as the preview.

These commands change no release:

| Command | Action |
| --- | --- |
| `workflow-kit status` | Show the installed release, hosts, choices and local edits offline. Add `--check` to look for updates. |
| `workflow-kit roles` | Create or refresh the worker roles of the installed release, and its skills under `--local` |

## Remove or eject the managed installation

Both commands work offline.

| Command | Result |
| --- | --- |
| `workflow-kit uninstall` | Remove the manifest, unchanged managed files and marked root link. Preserve and report modified files. |
| `workflow-kit eject` | Keep the guidance, license and integrations as editable project files. Remove the manifest and marker delimiters, leaving the link. |

1. Preview with one of the commands, then repeat it with `--apply`. Both require
   the marked block in `AGENTS.md`, unchanged. Eject also requires all managed
   files, and no outdated local role or skill. For a missing or outdated local
   one, run `workflow-kit roles --apply`. If you cannot meet these requirements,
   see [manual exits](manager.md#manual-uninstall-or-eject).
2. Review the retained files and repair dangling links.

Uninstall preserves content that existed before or that it does not know. It
deletes the root entry only if the manager created it and it becomes empty.

If interrupted, follow [recovery](manager.md#recover-interrupted-changes).

<a name="quick-start"></a>

## Install without the manager

Follow [standalone installation](standalone.md) to copy the files from verified
source, and later to upgrade or roll back.

## Fix a version mismatch

The command may be older or newer than the project or release if it reports one
of these messages:

- `Invalid component selection.`
- `Manifest ownership does not match selected files.`
- `Unsupported destination: …`, from `workflow-kit recover`
- `Unsupported workflow documentation layout.`

Find out which version of the command installed or last changed the project, for
example from whoever did it. Compare the source revisions too, because different
builds can report the same `--version`. Then:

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

## Optional integrations

For skills and other permissions, see [optional integrations](integrations.md).

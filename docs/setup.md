# Set up Workflow Kit

- [Managed releases](#manage-published-releases) pin a release per project
  and provide commands to upgrade, downgrade, roll back or remove it.
- [Standalone installation](#quick-start) copies guidance from a verified
  local source and leaves version management to you.

Commit either installation so contributors can read the guidance offline.
Prepare [required state publication](#required-state-publication) before
dispatching workers.

## Manage published releases

Requires Git, uv, Python 3.14.x and GitHub access. Obtain a verified
checkout or [source archive](setup/standalone.md#download-and-check-the-archive)
containing the manager outside your project. Install the command once.

```sh
uv tool install --python 3.14 "/path/to/verified/kit"
workflow-kit --version
workflow-kit versions
```

`--version` shows the version of the command. `versions` lists the published
kit releases you can install.

### Update the command

Get the newer verified source and reinstall. Do this before selecting a release
after v0.2.0. See
[upgrade from v0.2.0 or earlier](setup/manager.md#upgrade-from-v020-or-earlier).

```sh
uv tool install --reinstall --python 3.14 "/path/to/verified/kit"
```

### Install in your project

Before installing, [migrate any copied guidance](setup/manager.md#migrate-an-existing-installation).
A new install requires `.workflow-kit/` to be absent. Reconcile any existing
unmanaged directory, even if empty.

From the project root, preview the latest stable release with worker roles for
the hosts you use. Roles need a release after v0.2.0. Leave out `--host` to
install the guidance alone.

```sh
workflow-kit init --host codex claude
```

Review the paths, version and SHA. Every command that changes files only
previews until you add `--apply`.

```sh
workflow-kit init --host codex claude --apply
workflow-kit status
```

To choose a release, or to apply exactly the one you previewed, name its tag and
approved SHA. The SHA is required when the release notes have no
`Approved-Commit:` field. See
[release verification](setup/manager.md#release-selection-and-provenance).

```sh
workflow-kit init --version '<tag>' --approved-commit '<approved full commit SHA>' --host codex claude
```

Use literal paths with symlink-free ancestors and keep the project stable
between preview and apply. For another project, add `--project "/path/to/project"`.

The default install puts `AGENTS.md`, `docs/workflow.md`, the release's modules
and any review lenses, `LICENSE` and `manifest.json` under `.workflow-kit/`.
Your root `AGENTS.md` keeps local instructions and gains this link.

```markdown
<!-- workflow-kit:start -->
Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md).
<!-- workflow-kit:end -->
```

Commit the installed files, including the manifest and any roles. Add local
instructions outside the marked block.

If you use Claude Code and the project has a `CLAUDE.md`,
[import `AGENTS.md`](../adapters/claude/README.md#load-agentsmd) so that Claude
Code reads your own instructions there. The workflow
[loads without it](../adapters/claude/README.md#load-the-workflow).

### Choose your hosts

`--host` works with `init`, `use` and `upgrade`. It installs the
release's [worker roles](../adapters/README.md) for each host you name.

| Host | Location | Notes |
| --- | --- | --- |
| `codex` | `.codex/agents/` | [Codex](../adapters/codex/README.md) |
| `claude` | `.claude/agents/`, `.claude/rules/workflow-kit.md` | [Claude Code](../adapters/claude/README.md) |

**The list replaces your current hosts.** Name every host you want to keep.
Without `--host`, your hosts stay as they are.

| To do this | Preview with |
| --- | --- |
| Add Claude Code to a Codex project | `workflow-kit use --host codex claude` |
| Keep only Claude Code | `workflow-kit use --host claude` |
| Remove all roles | `workflow-kit use --host none` |
| Change the release and hosts together | `workflow-kit use '<tag>' --host claude` |

`use` without a tag keeps the installed release. Put a tag before `--host`, not
after it. The preview shows the new hosts and the previous ones, for example
`Hosts: codex, claude (was: codex)`. Repeat with `--apply`.

If a role already exists, see [role conflicts](setup/manager.md#role-conflicts).

### Add templates

| Flag | Installed files |
| --- | --- |
| `--templates` | Worker templates in `.workflow-kit/templates/` |
| `--github` | Issue and pull request templates in `.github/` |

Use these with `init`, `use` or `upgrade`, in the preview and with `--apply`.
Remove them with `--no-templates` or `--no-github`.

### Switch releases or roll back

| Command | Action |
| --- | --- |
| `workflow-kit status` | Show the installed release, hosts and local edits offline |
| `workflow-kit status --check` | Also check for available updates |
| `workflow-kit upgrade` | Select the highest newer stable release |
| `workflow-kit use '<tag>'` | Select a specific release in either direction |
| `workflow-kit rollback` | Restore the previous release with its own hosts and templates |

Reconcile local guidance edits before switching. Release changes require
GitHub access. Preview, then repeat with `--apply`. To apply exactly the release
you previewed, use
`workflow-kit use '<tag>' --approved-commit '<SHA>' --apply` with the same host
and template options.

`upgrade` needs a newer release. If there is none, change hosts or templates
with `use`. See [version changes](setup/manager.md#version-changes).

### Remove or eject the managed installation

Both commands work offline.

| Command | Result |
| --- | --- |
| `workflow-kit uninstall` | Remove the manifest, unchanged managed files and marked root link. Preserve and report modified files. |
| `workflow-kit eject` | Keep the guidance, license and integrations as editable project files. Remove the manifest and marker delimiters, leaving the link. |

Preview and repeat with `--apply`. These rules apply:

- Exit requires an intact root marker. Eject also requires all managed files.
  See [manual exits](setup/manager.md#manual-uninstall-or-eject).
- Uninstall preserves pre-existing and unknown content, deleting the root entry
  only if the manager created it and it becomes empty.
- Empty agents folders may remain, and you can delete them.
- Review retained files and repair dangling links.

If interrupted, follow [recovery](setup/manager.md#recover-interrupted-changes).

## Quick start

For standalone installation, [verify the source](setup/standalone.md#download-and-check-the-archive)
and extract it outside the project if using an archive. Use Python 3.14.x.
Preview the default files and any optional templates.

```sh
python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github
```

Review the selection, then repeat with `--apply`. The installer runs offline
without Git. Omit either flag to skip its templates. It does not install worker
roles, which [come from the manager](#choose-your-hosts). See the
[default files](setup/standalone.md#default-files),
[conflict handling](setup/standalone.md#adopt-selected-files),
[manual adoption](setup/standalone.md#manual-adoption) or
[standalone upgrades and rollback](setup/standalone.md#upgrade-or-roll-back).

## Required state publication

Current guidance requires the Linux reporting writer for every run that
dispatches a worker. The terminal viewer is optional.

Before any worker dispatch:

1. Keep a verified checkout or extracted archive outside the adopting project,
   matching the approved guidance revision.
2. Use uv and Python 3.14 to prepare the writer and its private state.
3. Follow the [monitor guide](monitor.md) and confirm readiness.

Keep orchestration pending if publication cannot be verified.

When adopting publication or switching revisions, reconcile existing work and
follow the [recovery and rollback procedure](monitor.md#recovery-and-rollback).

## Customize the project entry

In `AGENTS.md`:

- Add project context, development and verification commands, constraints and
  documentation links.
- Preserve stricter local rules, approvals and checks.
- For a standalone install, merge the existing entry by hand, retaining
  workflow, worker separation, approval and reflection routes.

Contributor-only Workflow Kit checks apply to Workflow Kit itself.

See the [example entry](setup/examples.md#example-project-entry).
For Python projects, run the [required checks](workflow/implementation.md#python)
locally and in blocking CI.

## Review adoption

Check that:

- the orchestrator follows the workflow index for new, resumed and exceptional
  assignments
- each brief names the worker's required reading
- workers follow their briefs
- the orchestrator and workers all honor worker and approval rules

In addition:

- Confirm recorded approval of existing work before publication.
- Confirm the host can publish and verify every assignment and handoff with the
  viewer closed.
- Try the
  [offline delegation exercise](setup/examples.md#check-assignment-exchanges-offline).

For your CI jobs:

- Require them on the default branch, using branch protection or a ruleset.
  Without that, GitHub allows merging when they fail. The manager does not
  change repository settings.
- Check that required jobs run on every pull request, because GitHub accepts a
  skipped job as passing.

Inspect the new files and, in Git projects, the status and diff. Record the
revision, selections, adaptations, conflicts and outstanding checks in the
work record. Review and commit through your project's process.

## Optional integrations

Follow the relevant guide using the same verified kit revision.

- [Worker roles](../adapters/README.md) for Codex and Claude Code
- [Git and GitHub permissions](setup/integrations.md#optional-permissions)
- [Acceptance-verification skill](setup/integrations.md#optional-acceptance-verification-skill)
- [Review skills](setup/integrations.md#optional-review-skills)

# Set up Workflow Kit

- [Managed releases](#manage-published-releases) pin a release per project
  and provide commands to upgrade, downgrade, roll back or remove it.
- [Standalone installation](#quick-start) copies guidance from a verified
  local source and leaves version management to you.

Commit either installation so contributors can read the guidance offline.
Prepare [required state publication](#required-state-publication) before
orchestrating work.

## Manage published releases

Requires Git, uv, Python 3.14.x and GitHub access. Obtain a verified
checkout or [source archive](setup/standalone.md#download-and-check-the-archive)
containing the manager outside your project. Install the CLI once.

```sh
uv tool install --python 3.14 "/path/to/verified/kit"
workflow-kit --version
workflow-kit versions
```

The first version command identifies the CLI package. The second lists
published stable kit releases.

### Install in your project

Before installing, [migrate any copied guidance](setup/manager.md#migrate-an-existing-installation).
A new install requires `.workflow-kit/` to be absent. Reconcile any existing
unmanaged directory, even if empty.

From the existing project root, preview the desired release. Replace the
example tag and SHA with the approved release details.

```sh
workflow-kit init --version v0.1.0 --approved-commit '<approved full commit SHA>'
```

Omit `--version` to preview the latest stable release. The manager reads the
`Approved-Commit:` field from release notes. Supply `--approved-commit`
when the field is missing. See [release verification](setup/manager.md#release-selection-and-provenance).

Every mutation previews changes by default. Review the paths, version and SHA,
then apply the same selection with `--apply`.

```sh
workflow-kit init --version v0.1.0 --approved-commit '<approved full commit SHA>' --apply
workflow-kit status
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

Commit the installed files, including the manifest. Add local instructions
outside the marked block.

### Optional managed components

| Flag | Installed files |
| --- | --- |
| `--templates` | Worker templates in `.workflow-kit/templates/` |
| `--github` | Issue and pull request templates in `.github/` |
| `--codex` | All eight roles in `.codex/agents/` |

Add the same flags to preview and apply. Check
[component selection and conflicts](setup/manager.md#optional-component-selection)
before enabling roles or changing components.

### Switch releases or roll back

| Command | Action |
| --- | --- |
| `workflow-kit status` | Inspect installed version and local edits offline |
| `workflow-kit status --check` | Check for available updates |
| `workflow-kit upgrade` | Select the highest newer stable release |
| `workflow-kit use v0.1.0` | Select a specific release in either direction |
| `workflow-kit rollback` | Restore the previous release and components |

Reconcile local guidance edits before switching. Release changes require
GitHub access. After preview, apply the exact selection with
`workflow-kit use <tag> --approved-commit <SHA> --apply` and the same component
flags, or run `workflow-kit rollback --apply` for rollback.
See [version changes](setup/manager.md#version-changes).

### Remove or eject the managed installation

Both commands work offline.

| Command | Result |
| --- | --- |
| `workflow-kit uninstall` | Remove the manifest, unchanged managed files and marked root link. Preserve and report modified files. |
| `workflow-kit eject` | Keep the guidance, license and integrations as editable project files. Remove the manifest and marker delimiters, leaving the link. |

Preview and repeat with `--apply`. Uninstall preserves pre-existing and
unknown content, deleting the root entry only if the manager created it
and it becomes empty. Review retained files and repair dangling links.
Exit requires an intact root marker. Eject also requires all managed files.
See [manual exits](setup/manager.md#manual-uninstall-or-eject).

If interrupted, follow [recovery](setup/manager.md#recover-interrupted-changes).

## Quick start

For standalone installation, [verify the source](setup/standalone.md#download-and-check-the-archive)
and extract it outside the project if using an archive. Use Python 3.14.x.
Preview the default files and any optional templates.

```sh
python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github
```

Review the selection, then repeat with `--apply`. The installer runs offline
without Git. Omit either flag to skip its templates. See the
[default files](setup/standalone.md#default-files),
[conflict handling](setup/standalone.md#adopt-selected-files),
[manual adoption](setup/standalone.md#manual-adoption) or
[standalone upgrades and rollback](setup/standalone.md#upgrade-or-roll-back).

## Required state publication

Current guidance requires the Linux reporting writer for every orchestrated
run. Keep a verified checkout or extracted archive outside the adopting
project, matching the approved guidance revision. Use uv and Python 3.14 to
prepare the writer and its private state. Follow the
[monitor guide](monitor.md) and confirm readiness before any worker dispatch.
The terminal viewer is optional. Keep orchestration pending if publication
cannot be verified.

When adopting publication or switching revisions, reconcile existing work and
follow the [recovery and rollback procedure](monitor.md#recovery-and-rollback).

## Customize the project entry

Add project context, development and verification commands, constraints and
documentation links to `AGENTS.md`. Preserve stricter local rules, approvals
and checks. For a standalone install, merge the existing entry by hand,
retaining workflow, worker separation, approval and reflection routes.
Contributor-only Workflow Kit checks apply to Workflow Kit itself.

See the [example entry](setup/examples.md#example-project-entry).
For Python projects, run the [required checks](workflow/implementation.md#python)
locally and in blocking CI.

## Review adoption

Check that agents follow the workflow index for new, resumed and exceptional
assignments and honor required reading, worker and approval rules. Confirm
recorded approval of existing work before delegated publication. Confirm
the host can publish and verify every assignment and handoff with the viewer
closed. Try the [offline delegation exercise](setup/examples.md#check-assignment-exchanges-offline).

Inspect the new files and, in Git projects, the status and diff. Record the
revision, selections, adaptations, conflicts and outstanding checks in the
work record. Review and commit through your project's process.

## Optional integrations

Follow the relevant guide using the same verified kit revision.

- [Codex roles](../adapters/codex/README.md)
- [Claude Code roles](../adapters/claude/README.md), copied manually
- [Git and GitHub permissions](setup/integrations.md#optional-permissions)
- [Acceptance-verification skill](setup/integrations.md#optional-acceptance-verification-skill)
- [Review skills](setup/integrations.md#optional-review-skills)

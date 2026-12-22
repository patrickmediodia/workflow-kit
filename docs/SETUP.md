# Set up Workflow Kit

Choose how to adopt the kit in your project.

- [Managed releases](#manage-published-releases) give each project its own
  pinned release, with commands to update, roll back, uninstall or eject.
- [Standalone or manual adoption](#quick-start) installs files from a
  verified local source and lets you manage changes yourself.

Both approaches provide checked-in guidance that your agents can follow
offline.

## Manage published releases

Install Git, uv and Python 3.14.x. Obtain a verified checkout or source archive
containing the manager outside the adopting project. Follow the
[archive verification instructions](STANDALONE.md#download-and-check-the-archive)
if using an archive. Install the manager as an isolated tool from the verified
source.

```sh
uv tool install --python 3.14 "/path/to/verified/kit"
workflow-kit --version
workflow-kit versions
```

The first version command identifies the installed CLI package. The second
lists published stable Workflow Kit releases, newest version first.

If the project contains copied guidance, follow
[migration](MANAGER.md#migrate-an-existing-installation) first.
For a new managed installation, ensure `.workflow-kit/` is absent.
Reconcile any existing unmanaged directory, including an empty directory.

From the root of an existing project directory, preview the desired release.
Substitute its tag and maintainer-approved full commit SHA.

```sh
workflow-kit init --version v0.1.0 --approved-commit '<approved full commit SHA>'
```

A release needs a maintainer-approved full commit SHA. The explicit SHA is
required for older releases without the `Approved-Commit:` field. Omitting
`--version` on a new installation selects the highest published stable
release. See [release selection and provenance](MANAGER.md#release-selection-and-provenance).

Review the selected version, commit and affected paths. Apply the same
selection with `--apply`, then inspect the installed state.

```sh
workflow-kit init --version v0.1.0 --approved-commit '<approved full commit SHA>' --apply
workflow-kit status
```

All mutations preview by default and require `--apply` to write files.
Keep the project stable between preview and apply. Use literal project paths
with symlink-free ancestors. To operate from another directory, add
`--project "/path/to/project"` to any project command.

The default installation adds these paths.

```text
project/
  AGENTS.md
  .workflow-kit/
    AGENTS.md
    LICENSE
    manifest.json
    docs/
      workflow.md
      workflow/
        (all ten workflow modules)
```

The root entry keeps the project's own content and gains this block.

```markdown
<!-- workflow-kit:start -->
Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md).
<!-- workflow-kit:end -->
```

Commit these files, including the manifest, so contributors can follow
the guidance from a fresh clone without installing the manager. Keep your
project-specific instructions outside the marked block.

### Optional managed components

| Flag | Installed files |
| --- | --- |
| `--templates` | Worker dispatch, handoff and review templates under `.workflow-kit/templates/` |
| `--github` | Issue and pull request templates under `.github/` |
| `--codex` | All eight adapter roles under `.codex/agents/` |

Add selected flags to both preview and apply commands. See [component selection](MANAGER.md#optional-component-selection) for
checks before enabling Codex roles and how to change components later.

### Switch releases or roll back

Use `workflow-kit status` offline to inspect the installed version and
local changes. Add `--check` to look for updates on GitHub.

| Command | Action |
| --- | --- |
| `workflow-kit upgrade` | Select the highest newer stable release |
| `workflow-kit use v0.1.0` | Select an exact published release, newer or older |
| `workflow-kit rollback` | Restore the preceding successful version and component selection |

Version changes and rollback require access to GitHub. Save and reconcile
local guidance edits before switching. Preview the operation and repeat the
selected command with `--apply` after reviewing the version and SHA.
For a reviewed upgrade selection, use the explicit version and approved
commit with `use` when applying. See
[version change details](MANAGER.md#version-changes).

### Remove or eject the managed installation

Both commands work offline.

- `workflow-kit uninstall` removes unchanged managed files, ownership metadata
  and the marked root entry block. It preserves and reports modified files
  and leaves pre-existing and unknown content alone. A manager-created
  root entry is removed only if it would otherwise be empty. Review retained
  files and repair any dangling references.
- `workflow-kit eject` keeps the guidance, license and integrations at
  their current paths, removes the manifest and replaces the root marker
  with its ordinary link. You can then edit the guidance directly.

Preview the desired command and repeat it with `--apply`. Edited, missing
or ambiguous markers block automatic exit. Eject requires all managed
files to be present. For manual equivalents, follow
[manual uninstall or eject](MANAGER.md#manual-uninstall-or-eject).

If a change is interrupted, preserve the transaction journal and follow
[recovery](MANAGER.md#recover-interrupted-changes) before making other changes.

## Quick start

The standalone installer supports verified local sources and runs offline
with the Python 3.14 standard library, even from a renamed extracted kit
directory without Git.

1. [Verify the source ZIP](STANDALONE.md#download-and-check-the-archive) or use
   a verified local candidate. Extract it outside your project.
2. Check that `python3 --version` reports Python 3.14.x. Preview, then apply
   from any directory, substituting the kit and project paths.

   ```sh
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github --apply
   ```

   The [default files](STANDALONE.md#default-files) include the entry,
   modular workflow guide and license. See the
   [installer behavior](STANDALONE.md#adopt-selected-files) for conflict and
   retry handling. Omit optional flags to skip the
   corresponding templates. Codex projects can opt into
   [GitHub read permissions](INTEGRATIONS.md#optional-codex-github-read-permissions).
3. For conflicts or unsupported environments, follow
   [manual adoption](STANDALONE.md#manual-adoption). See
   [standalone upgrades and rollback](STANDALONE.md#upgrade-or-roll-back)
   for existing installations.

## Customize the project entry

Keep `AGENTS.md` concise. Add a project overview, actual development and
verification commands, local constraints and relevant documentation links.
Preserve stricter requirements, human approval rules and configured checks.
Keep detailed shared procedures in the workflow modules.

For a standalone or manual installation, merge the entry by hand if the
project already has one. Retain the workflow, worker separation, approval and
reflection routes. The Workflow Kit contributor checks apply only when
working on Workflow Kit itself. See the
[example project entry](ADOPTION-EXAMPLES.md#example-project-entry).

For Python projects, run the
[formatting, linting, type checks and tests](workflow/implementation.md#python)
locally and in blocking CI.

## Review adoption

Check that your coding agent follows the entry and workflow index for an
assignment, a resumed change and an exception. Confirm it reads the required
procedures and respects the project's worker and approval rules. For existing
work, confirm recorded human approval covers the current mandate before
using delegated publication. Try the
[offline delegation exercise](ADOPTION-EXAMPLES.md#check-assignment-exchanges-offline)
to check exchanges between the orchestrator and separate workers.

Inspect `git status --short`, `git diff` (for Git projects) and each new file.
Record the revision, selections, adaptations, conflicts and outstanding
checks in the issue or existing work record. Review and commit through the
project's established process.

## Optional integrations

Use files from the same verified source and preserve existing role names,
skills and settings.

- [Codex roles](../adapters/codex/README.md)
- [Codex GitHub read permissions](INTEGRATIONS.md#optional-codex-github-read-permissions)
- [Live reporting and monitor](INTEGRATIONS.md#optional-local-monitor)
- [Acceptance-verification skill](INTEGRATIONS.md#optional-acceptance-verification-skill)
- [Review skills](INTEGRATIONS.md#optional-review-skills)

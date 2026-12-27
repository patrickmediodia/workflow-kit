# Standalone installation and source verification

Use this guide to check a Workflow Kit source archive, install the kit from it
without the manager, and later upgrade or roll back. To use the manager instead,
see [set up Workflow Kit](README.md); check its source with the same archive
checks.

1. [Download and check the archive](#download-and-check-the-archive).
2. Install with the [installer](#adopt-selected-files) or
   [by hand](#manual-adoption).
3. [Finish the installation](#finish-the-installation).

Later, [upgrade or roll back](#upgrade-or-roll-back).

## Download and check the archive

Stop if you cannot establish the approved SHA or verify its archive.

1. Record the maintainer-approved full 40-character commit SHA.
2. Download the source ZIP from
   [GitHub Releases](https://github.com/patrickmediodia/workflow-kit/releases)
   or use this commit-pinned URL.

   ```text
   https://github.com/patrickmediodia/workflow-kit/archive/<SHA>.zip
   ```

   Before you use a tag ZIP, verify that the release tag resolves to the approved
   SHA. Use the commit ZIP if the tag is missing or differs.
3. Check readability with `unzip -t archive.zip` and the comment with
   `unzip -z archive.zip`. Any comment must match the SHA. A
   [local candidate](../releasing.md#check-the-candidate) must have the SHA
   comment.
4. Inspect names and types with `unzip -Z1 archive.zip` and
   `unzip -Z -l archive.zip`. Require one enclosing directory containing exactly
   the approved regular files. Reject duplicate paths, unexpected directories,
   symlinks, absolute paths and traversal components (`..`). See
   [expected source files](#expected-source-files).
5. Extract into a new directory outside the project. Compare its root with a
   reference copy verified against the approved commit, using `diff -r`. Stop on
   differences or if the reference is unavailable.
6. For a tag ZIP, repeat steps 3 to 5 on the commit ZIP in a separate directory,
   and compare both roots with `diff -r`. Root names and ZIP encoding may differ.

### Expected source files

Use the approved revision's exact file list, including hidden paths
(`git ls-tree -r --name-only <SHA>`), or run `find . -type f | sort` in the
verified reference source. Source ZIPs contain no Git history.

## Adopt selected files

The [installer](../../scripts/init.py) copies the [default files](#default-files)
and any templates you choose. It runs offline without Git.

1. Keep the verified source outside the project.
2. With Python 3.14.x, preview. Omit `--templates` or `--github` to skip those
   templates.

   ```sh
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github
   ```

3. Review the additions, identical files and conflicts.
4. Repeat with `--apply`. It creates only missing files. Repeating an
   installation changes nothing.

Keep source and target stable while you do this. Use literal paths with
symlink-free ancestors.

**If the preview is blocked,** the installer adds no files. Conflicts, missing
sources, incompatible path types, symlinks or destinations inside the kit block
the whole selection. Finish by [manual adoption](#manual-adoption) when you keep
your own adaptations.

**If a write or I/O failure interrupts the apply,** inspect the reported
additions, including potentially incomplete files. Then either:

- keep the correct additions, remove any confirmed incomplete new file and retry,
  or
- undo only reviewed additions that remain unchanged.

The installer does not install worker roles or
[GitHub read permissions](../../scripts/permissions/github-reads.md), which
[come from the manager](README.md#install-the-command). Git initialization,
staging, skill installation, role activation, permissions and publication are
manual decisions.

## Manual adoption

1. Inspect all source and destination paths, including ancestors and links.
   Create the project directory and initialize Git if desired.
2. Copy the [default files](#default-files), and merge conflicts by hand.
   Preserve local rules, host controls, CI, human approvals and review policies.
   Preserve existing licenses, and merge any missing MIT copyright and permission
   notice into `LICENSE.workflow-kit`.
3. Check the adopted guide's links and adapt routes to existing local
   documentation.
4. Optionally copy the [worker templates](../../workflow/templates/)
   (`--templates`) and the GitHub [issue](../../.github/ISSUE_TEMPLATE/task.md)
   and [pull request](../../.github/pull_request_template.md) templates
   (`--github`) to their original paths. Add GitHub templates on the default
   branch.

## Finish the installation

1. [Customize the project entry](README.md#customize-the-project-entry).
2. Prepare [required state publication](README.md#required-state-publication)
   before you dispatch any worker. Keep the verified source for the reporting
   tools.
3. [Review the adoption](README.md#review-adoption), and commit.

## Default files

Adopt these files together at their original paths, except for the license.

| Source | Project destination |
| --- | --- |
| [AGENTS.md](../../AGENTS.md) | `AGENTS.md` |
| [workflow/README.md](../../workflow/README.md) | `workflow/README.md` |
| [Workflow modules](../../workflow/) | `workflow/*.md` |
| [Review lenses](../../workflow/lenses/) | `workflow/lenses/*.md` |
| [LICENSE](../../LICENSE) | `LICENSE.workflow-kit` |

The [installer](../../scripts/init.py) defines the exact default and optional
file selections. Contributor guidance and CI belong to Workflow Kit itself.

## Upgrade or roll back

For managed installations, see
[switch releases or roll back](README.md#switch-releases-or-roll-back).

To upgrade:

1. Obtain the verified new source and the recorded prior revision. Back up
   selected files and local work, and record existing paths.
2. Preview with the intended flags. Review every conflict and addition. Compare
   the prior source, current files and new source, then merge conflicts manually.
3. Merge the current `AGENTS.md`. Retain entry headings for existing references
   and preserve local context, stricter rules, licenses, host restrictions,
   approval authorities and checks. See
   [customize the project entry](README.md#customize-the-project-entry).
4. Adopt the entry, index, modules and review lenses together. Reconcile
   templates, roles and references. Reassess in-flight review requirements
   against the adopted [risk rules](../../workflow/risk.md), retaining agreed
   minimum requirements and applicable prior evidence.
5. Confirm the matching [state publisher](README.md#required-state-publication).
   Reconcile existing work and pending publication using the
   [cutover procedure](../monitor/README.md#recovery-and-rollback). Verify routes
   and current state before dispatch.
6. Record both revisions and changes, and
   [review adoption](README.md#review-adoption).

To roll back, preserve later edits, local content and licenses throughout:

1. Compare the saved pre-upgrade files with the current state.
2. Restore the prior entry, guide, reporting tools and references together after
   you reconcile pending publication. Preserve prior state and host history using
   the [recovery and rollback procedure](../monitor/README.md#recovery-and-rollback).
3. Remove only reviewed unchanged additions that the restored guidance does not
   require. Reconcile edited additions by hand.
4. Verify the restored routes and record the rollback.

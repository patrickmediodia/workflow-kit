# Standalone installation and source verification

Check a Workflow Kit source archive, install the kit from it without the
manager, and later upgrade or roll back. Install with the
[installer](#adopt-selected-files) or [by hand](#manual-adoption), then
[finish the installation](#finish-the-installation). If you use the
[manager](README.md) instead, run the same archive checks on its source. A
[verified checkout](README.md#install-the-command), from steps 1 and 2 there,
also works as source, without an archive.

## Download and check the archive

You need Git, `unzip`, `tar` and `diff`. Stop if you cannot establish the
approved SHA or verify its archive.

1. Record the maintainer-approved full 40-character commit SHA. It is on the
   `Approved-Commit:` line of the release notes on
   [GitHub Releases](https://github.com/patrickmediodia/workflow-kit/releases),
   or a maintainer gives it to you.
2. Download the source ZIP from
   [GitHub Releases](https://github.com/patrickmediodia/workflow-kit/releases)
   or use this commit-pinned URL.

   ```text
   https://github.com/patrickmediodia/workflow-kit/archive/<SHA>.zip
   ```

   Before you use a tag ZIP, verify that the release tag resolves to the approved
   SHA. Use the commit ZIP if the tag is missing or points to another commit.
3. Check readability with `unzip -t archive.zip` and the comment with
   `unzip -z archive.zip`. If the ZIP has a comment, it must equal the SHA. A
   [local candidate](../releasing.md#check-the-candidate) must have the SHA
   comment.
4. Clone the kit and make a reference copy of the approved commit, in new
   folders outside the project. If a command fails, stop.

   ```sh
   git clone https://github.com/patrickmediodia/workflow-kit.git "/path/to/clone" &&
     mkdir "/path/to/reference" &&
     git -C "/path/to/clone" archive '<SHA>' | tar -x -C "/path/to/reference"
   ```

5. Inspect names and types with `unzip -Z1 archive.zip` and
   `unzip -Z -l archive.zip`. Require one enclosing directory containing exactly
   the approved regular files. Reject duplicate paths, unexpected directories,
   symlinks, absolute paths and traversal components (`..`). See
   [expected source files](#expected-source-files).
6. Extract into a new directory outside the project. Compare its root with the
   reference copy from step 4, using `diff -r`. Stop on differences or if the
   reference is unavailable.
7. For a tag ZIP, repeat steps 3, 5 and 6 on the commit ZIP in a separate
   directory, and compare both roots with `diff -r`. Root names and ZIP encoding
   may differ.

The extracted root is your verified source. Then return to
[Install the command](README.md#install-the-command), step 3, or
[adopt selected files](#adopt-selected-files).

### Expected source files

For step 5, list the approved revision's files, with hidden paths: run
`git -C "/path/to/clone" ls-tree -r --name-only <SHA>`, or
`find . -type f | sort` in the reference copy. Source ZIPs have no Git history.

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

**If the preview is blocked** by a conflict, missing source, wrong path type,
symlink or destination inside the kit, no file is added. If your own files
conflict, finish by [manual adoption](#manual-adoption).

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
3. Check the links in the copied guides, and point links to your own documents
   where you have them.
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
3. [Review the adoption](README.md#review-adoption), which ends with the commit.

## Default files

Adopt these files together at their original paths, except for the license.

| Source | Project destination |
| --- | --- |
| [AGENTS.md](../../AGENTS.md) | `AGENTS.md` |
| [workflow/README.md](../../workflow/README.md) | `workflow/README.md` |
| [Workflow modules](../../workflow/) | `workflow/*.md` |
| [Review lenses](../../workflow/lenses/) | `workflow/lenses/*.md` |
| [LICENSE](../../LICENSE) | `LICENSE.workflow-kit` |

The installer defines the exact default and optional file selections.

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
   Reconcile existing work and pending publication using "Recovery and rollback"
   in its monitor guide. Verify routes and current state before dispatch.
6. Record both revisions and changes, and
   [review adoption](README.md#review-adoption).

To roll back, preserve later edits, local content and licenses throughout:

1. Compare the saved pre-upgrade files with the current state.
2. Restore the prior entry, guide, reporting tools and references together after
   you reconcile pending publication. Preserve prior state and host history using
   "Recovery and rollback" in the
   [monitor guide](README.md#required-state-publication).
3. Remove only reviewed unchanged additions that the restored guidance does not
   require. Reconcile edited additions by hand.
4. Verify the restored routes and record the rollback.

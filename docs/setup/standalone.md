# Standalone installation and source verification

Verify your local source, then follow the [quick start](../setup.md#quick-start)
or [manual adoption](#manual-adoption). The installer runs offline. Use
the same archive checks for the release manager's source.

## Download and check the archive

Record the maintainer-approved full 40-character commit SHA. Download the
source ZIP from [GitHub Releases](https://github.com/patrickmediodia/workflow-kit/releases)
or use this commit-pinned URL.

```text
https://github.com/patrickmediodia/workflow-kit/archive/<SHA>.zip
```

Verify that the release tag resolves to the approved SHA before using a
tag ZIP. Use the commit ZIP if the tag is missing or differs. Stop if you
cannot establish the approved SHA or verify its archive.

1. Check readability with `unzip -t archive.zip` and the comment with
   `unzip -z archive.zip`. Any comment must match the SHA. Require the
   SHA comment for a [local candidate](../releasing.md#check-the-candidate).
2. Inspect names and types with `unzip -Z1 archive.zip` and
   `unzip -Z -l archive.zip`. Require one enclosing directory containing
   the exact approved regular files. Reject duplicate paths, unexpected
   directories, symlinks, absolute paths and traversal components (`..`).
   See [expected source files](#expected-source-files).
3. Extract into a new directory outside the project. Compare its root to
   a reference copy verified against the approved commit using `diff -r`.
   Stop on differences or if the reference is unavailable.
4. For tag ZIPs, repeat these checks on the commit ZIP in a separate
   directory and compare both roots with `diff -r`. Root names and ZIP
   encoding may differ.

### Expected source files

Use the approved revision's exact file list, including hidden paths
(`git ls-tree -r --name-only <SHA>`), or run `find . -type f | sort` in
the verified reference source. Source ZIPs contain no Git history.

## Default files

Adopt these files together at their original paths, except for the license.

| Source | Project destination |
| --- | --- |
| [AGENTS.md](../../AGENTS.md) | `AGENTS.md` |
| [docs/workflow.md](../workflow.md) | `docs/workflow.md` |
| [Workflow modules](../workflow/) | `docs/workflow/*.md` |
| [Review lenses](../workflow/lenses/) | `docs/workflow/lenses/*.md` |
| [LICENSE](../../LICENSE) | `LICENSE.workflow-kit` |

The [installer](../../scripts/init.py) defines the exact default and optional
file selections. It does not install worker roles, which
[come from the manager](../setup.md#choose-your-hosts). Keep the verified source
for the [required reporting tools](../setup.md#required-state-publication).
Contributor guidance and CI belong to Workflow Kit itself.

## Adopt selected files

[Init](../../scripts/init.py) previews additions, identical files and conflicts.
A clean preflight with `--apply` creates missing files exclusively. Repeat
installation changes nothing.

Conflicts, missing sources, incompatible path types, symlinks or destinations
inside the kit block the whole selection. Use literal paths with symlink-free
ancestors. Finish manually when retaining adaptations.

Keep source and target stable. If an intervening write or I/O failure interrupts
application, inspect reported additions, including potentially incomplete files.
Keep correct additions and retry after removing any confirmed incomplete new
file, or undo only reviewed additions that remain unchanged.

Git initialization, staging, skill installation, role activation, permissions
and publication are manual decisions.

## Manual adoption

Inspect all source and destination paths, including ancestors and links. Create
the project directory and initialize Git if desired.

- Copy the [default files](#default-files). Merge conflicts by hand.
  Preserve local rules, host controls, CI, human approvals and review
  policies. Preserve existing licenses and merge any missing MIT copyright
  and permission notice into `LICENSE.workflow-kit`. Check the adopted
  guide's links and adapt routes to existing local documentation.
- Optionally copy the [worker templates](../../templates/) (`--templates`) and
  GitHub [issue](../../.github/ISSUE_TEMPLATE/task.md) and
  [pull request](../../.github/pull_request_template.md) templates (`--github`)
  to their original paths. Add GitHub templates on the default branch.
- Optionally copy reviewed [Codex GitHub read permissions](../../scripts/permissions/github-reads.md#codex-adoption)
  (`--codex-github-reads`) at their original path.
- Prepare [required state publication](../setup.md#required-state-publication)
  before dispatching any worker.

## Upgrade or roll back

For managed installations, see [switch releases or roll back](../setup.md#switch-releases-or-roll-back).

1. Obtain the verified new source and recorded prior revision. Back up
   selected files and local work, and record existing paths.
2. Preview with the intended flags. Review every conflict and addition.
   Compare the prior source, current files and new source, then merge
   conflicts manually.
3. Choose the migration path for the current AGENTS.md.

   - **Former all-in-one entry.** Move shared procedures into the workflow
     index and modules. Keep project-specific instructions.
   - **Earlier modular entry.** Move detailed engineering principles, general
     coding requirements and reflection rules to their updated sections.
     Reconcile local additions there.
   - **Entry that tells every participant to read the workflow index.** Replace
     that paragraph with the current one. Do the same in local dispatch
     guidance, customized roles and any `CLAUDE.md` that repeats it.

   Retain entry headings for existing references and preserve local context,
   stricter rules, licenses, host restrictions, approval authorities and
   checks. See [customize the project entry](../setup.md#customize-the-project-entry).
4. Adopt the entry, index, modules and review lenses together. Reconcile
   templates, roles and references. Reassess in-flight review requirements
   against the adopted [risk rules](../workflow/risk.md), retaining agreed
   minimum requirements and applicable prior evidence.
5. Confirm the matching [state publisher](../setup.md#required-state-publication).
   Reconcile existing work and pending publication using the
   [cutover procedure](../monitor.md#recovery-and-rollback). Verify routes and
   current state before dispatch. Record both revisions and changes, and
   [review adoption](../setup.md#review-adoption).

To roll back, preserve subsequent edits, local content and licenses throughout
these steps:

1. Compare saved pre-upgrade files with the current state.
2. Restore the prior entry, guide, reporting tools and references together after
   reconciling pending publication. Preserve prior state and host history using
   the [recovery and rollback procedure](../monitor.md#recovery-and-rollback).
3. Remove only reviewed unchanged additions that the restored guidance does not
   require. Reconcile edited additions by hand.
4. Verify the restored routes and record the rollback.

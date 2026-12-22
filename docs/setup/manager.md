# Managed installation reference

For normal installation, version changes and removal, see the
[setup guide](../setup.md#manage-published-releases).

## Release selection and provenance

The manager lists published stable `vMAJOR.MINOR.PATCH` releases from
`patrickmediodia/workflow-kit` in descending numeric order. Each requires a
maintainer-approved full 40-character commit SHA from the release notes
(`Approved-Commit:`) or an independently approved release record
(`--approved-commit`). A tag alone is insufficient. The manager verifies the
tag resolves to that SHA and reads expected regular files from its Git tree
without executing release code. Conflicting pins, unavailable releases and
unsupported layouts stop the operation.

The manifest records the version, commit, components, owned paths and SHA-256
checksums, marker ownership and the previous successful selection.

## Optional component selection

Version switches retain existing components. Use the
[component flags](../setup.md#optional-managed-components) with `init`, `use`
or an upgrade to a newer version. Disable components with `--no-templates`,
`--no-github` or `--no-codex`. To change components only, use the installed
version. The manager adapts template and role references and rejects
pre-existing files at new destinations, even if identical.

Before adding Codex roles, check personal and built-in names for conflicts.
The manager checks project-local roles and config. Follow the
[adapter guide](../../adapters/codex/README.md#copy-selected-roles) for host
compatibility, trust, activation and individual role installation.
Project settings, CI, permissions, skills and trust stay separately managed.

## Version changes

Switches check installed checksums and the root marker. Rollback fetches and
verifies the previous recorded release pin, then makes the former current
selection the previous one. Missing history blocks rollback. Reapplying an
identical selection leaves files and history unchanged.

When changing guidance that requires state publication, reconcile pending
publication before switching. Use the matching reporting tools, preserve
state and history, and verify current state before dispatch. Reassess in-flight
review requirements against the adopted risk rules, retaining agreed minimum
requirements and applicable prior evidence. Follow the
[cutover procedure](../monitor.md#recovery-and-rollback).

## Manual uninstall or eject

If [automatic exit](../setup.md#remove-or-eject-the-managed-installation)
is blocked, save a project snapshot. Reconcile the marker and local edits
by hand. Check manifest paths against the [installation layout](../setup.md#manage-published-releases) and
verify ownership, including external templates and roles, against recorded
SHA-256 checksums. If the manifest is missing or unreliable, establish
ownership from a reviewed snapshot before deletion.

- **Uninstall.** Remove only unchanged owned files and the exact marked root
  block, including the added newline if marker `separator` is true. Remove
  the root entry only if `root_created` is true and the entry becomes empty.
  Keep modified and unknown files.
- **Eject.** Keep the installed guidance, license and integrations. Remove
  the marker delimiters and retain the ordinary link.

Remove the manifest after reconciling paths. Remove only empty kit directories.
Verify that remaining guidance and integrations resolve, review the changes
and record the exit.

## Recover interrupted changes

Reserve `.workflow-kit.transaction/` in the project root for the temporary
recovery journal. If interrupted, preserve it, confirm the original process
has exited and stop other project writers. POSIX hosts enforce mutual
exclusion with a directory lock. Prevent concurrent recovery yourself
on other hosts.

```sh
workflow-kit recover
```

Review the recovery preview, then repeat with `--apply` and check status.
Recovery restores the earlier file state if the change was uncommitted.
Committed changes stay applied. A success with a cleanup warning means
recovery will finish removing the journal and empty managed directories.

Later edits can block recovery of an uncommitted change. Preserve the journal
and current files. Compare snapshots, expected results and current state,
then reconcile local edits before retrying. Use project history or your
backup if needed, and review the restored files before resuming.

## Migrate an existing installation

The manager detects likely copied installs by `LICENSE.workflow-kit` or
recognizable `docs/workflow.md` content and blocks initialization while
those signals remain. Confirm ownership using source content.

1. Record the prior revision and components. Back up all project files,
   including uncommitted and untracked work, outside the project. Compare
   adopted files with the [standalone file list](standalone.md#default-files)
   and optional components at the verified prior revision.
2. Retire confirmed exact copies from the entry, guide, separate license and
   selected integrations. Separate shared and local instructions in a
   customized `AGENTS.md`. Keep local additions from modified files in
   project-owned paths and update links. Preserve local rules, approvals,
   license notices, settings and permissions. Resolve conflicting managed
   destinations or leave those components unmanaged.
3. [Preview and apply installation](../setup.md#manage-published-releases).
   Inspect every destination and the entry block. Check status, update links
   to the managed directory and [verify adoption](../setup.md#review-adoption).
   Confirm matching reporting tools and reconcile existing work as described
   under [version changes](#version-changes).
4. Review the diff against the snapshot with the maintainer. Record both
   revisions and reconciled paths.

To reverse migration, compare the snapshot with current files and preserve
subsequent local edits. Restore the prior guidance, integrations, entry and
references from the snapshot, removing only reviewed managed additions.
Recheck local policy, license and workflow routes before recording the
reversal. The manager's `rollback` restores only a previous managed selection.

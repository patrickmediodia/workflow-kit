# Managed installation reference

See [setup](SETUP.md#manage-published-releases) for the commands to install,
switch and remove published releases.

## Release selection and provenance

The manager lists published stable releases of
`patrickmediodia/workflow-kit`, newest numeric version first. Each release
needs a maintainer-approved 40-character commit SHA. The manager obtains it
from the `Approved-Commit:` field in the release notes, or from an explicit
`--approved-commit` supplied by the user from an approved release record.
A version tag alone is insufficient. The manager resolves the release tag to
that commit and reads selected regular files from the verified Git tree
without executing release code. If an explicit SHA conflicts with the release
record or an existing pin, the operation stops.

Conflicts and unsupported release layouts stop the operation. Use the
same explicit selection and approved commit for the preview and apply steps
described in the [setup guide](SETUP.md#manage-published-releases).

The manifest at `.workflow-kit/manifest.json` records the version, commit,
components, owned paths and SHA-256 checksums, marker ownership and the
preceding successful selection. Commit it with the installed guidance.

## Optional component selection

Use the [managed component flags](SETUP.md#optional-managed-components)
during `init`, `use` or an upgrade to a newer version.
Version switches preserve the current component selection unless explicitly
enabled or disabled with `--templates`, `--no-templates`, `--github`,
`--no-github`, `--codex` or `--no-codex`. The manager adapts the applicable
template and role references for the managed directory. Existing files at
new destinations block the selection, even if their contents match.

Before selecting Codex roles, check for name conflicts with personal and
built-in roles. The manager checks project-local definitions and project
configuration. Follow the [adapter setup](../adapters/codex/README.md#copy-selected-roles)
to check host compatibility, trust and activation. Permission rules and
skills remain separately managed using their respective setup instructions.
To use individual roles, follow the manual adapter instructions. The manager
preserves project settings, CI, permissions and trust.

## Version changes

Use the current version with explicit component flags to change only those
components. Rollback fetches and re-verifies the preceding successful
selection's recorded pin. A successful rollback makes the formerly current
selection the new preceding selection. Reapplying an identical
selection leaves the installed files and history unchanged. Unavailable
releases or missing rollback history stop the operation.

Switching checks installed checksums and the root marker.

## Manual uninstall or eject

If the automated [uninstall and eject](SETUP.md#remove-or-eject-the-managed-installation)
commands cannot proceed, reconcile the marker and local edits by hand.
Review the resulting project and record the change.

For a manual equivalent, first save a project snapshot. With the manifest
from the last successful operation, identify the owned files, including
selected external templates and roles, and review them against their recorded
SHA-256 checksums. Use the [fixed installation paths](SETUP.md#manage-published-releases).
For uninstall, remove only the owned unchanged files and the exact managed block,
including the extra newline if the manifest's marker `separator` is true.
Remove the root entry only if the manifest records `root_created` and it is
otherwise empty. Retain modified files and all other content. For eject,
retain all content, remove only the marker delimiters and keep the ordinary
link intact. Verify that the guidance and integrations still resolve. In
either case, remove the ownership manifest after reconciling the paths and
remove only empty kit directories. Do not delete the entire kit directory
if it contains unknown or locally edited files. If the manifest is missing
or unreliable, establish ownership from a reviewed snapshot before deletion.

## Recover interrupted changes

If a process was interrupted, preserve the temporary journal at
`.workflow-kit.transaction/` in the project root. Stop the original process
before recovery.
POSIX hosts enforce mutual exclusion with a directory lock. On other hosts,
confirm the original process has exited yourself and prevent concurrent
operations. Keep other project writers stopped during recovery.

```sh
workflow-kit recover
workflow-kit recover --apply
workflow-kit status
```

Recovery restores the pre-operation file state for an uncommitted change.
Once all file mutations have succeeded and the journal records the commit,
the new file state is retained. If final cleanup fails, the applied operation
reports success with a warning and recovery finishes cleanup of the temporary
journal and empty managed directories. Changes made since an interrupted
uncommitted operation can block recovery. If that occurs,
preserve the journal and current files, compare the pre-operation snapshots
and expected results with the current state, and reconcile local edits before
retrying. A snapshot or project history can also help you restore the prior
version. Review the restored project before resuming work.

## Migrate an existing installation

A previous copy-based adoption may contain project-owned instructions mixed
with shared guidance. The manager identifies likely older installs from
`LICENSE.workflow-kit` or recognizable `docs/workflow.md` content and blocks
installation while those signals remain. It cannot establish ownership
from names alone. The following procedure also applies to earlier customized
adoptions whose layout differs.

1. Record the prior source revision and optional components. Back up the
   project, including uncommitted and untracked work, in a snapshot outside
   the project. Use a verified copy of the prior source and the
   [standalone default files](STANDALONE.md#default-files) and optional
   component lists to compare the adopted files to their original bytes.
2. Retire exact duplicates of the prior source from the root entry, guide,
   separate license and selected integrations, after confirming they were
   previously adopted. For a customized install, separate shared instructions
   from project-specific additions in `AGENTS.md`. Preserve local guidance
   from modified modules, templates and role files in project-owned paths,
   updating references as needed. Retain any stricter policies, approval
   authorities, license notices, settings and permission rules. Resolve
   conflicts with the new managed destinations, or leave that component
   unmanaged. Never discard a file merely because its name resembles the
   kit's.
3. Preview and apply a managed installation using the desired version and
   components. Review every destination and the newly added entry block.
   Check `workflow-kit status`, update references to the managed directory
   and verify that the entry, workflow routes and local integrations work.
   Follow [review adoption](SETUP.md#review-adoption) with your actual
   project paths.
4. Review the resulting changes against the snapshot with the project
   maintainer and record the prior and new revisions and reconciled paths.

To reverse the migration, compare the snapshot and current state, preserve
any subsequent local edits, and reinstall the prior copied guidance and
integrations from the snapshot while removing only reviewed managed
additions. Restore the prior root entry and references together. Recheck the
workflow routes, retained local policy and license before recording the
rollback. This migration reversal differs from the manager's rollback of an
already managed release selection.

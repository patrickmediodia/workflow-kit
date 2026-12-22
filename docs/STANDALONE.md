# Standalone installation and source verification

The standalone installer uses a verified local source and runs offline.
Use the [quick start](SETUP.md#quick-start) to install it, or follow
[manual adoption](#manual-adoption) to copy or merge the files yourself.
These instructions also cover verification of source archives used to install
the release manager.

## Download and check the archive

Obtain the approved full 40-character commit SHA from the maintainer's release
record and record it in your project. Download its source ZIP from
[GitHub Releases](https://github.com/patrickmediodia/workflow-kit/releases)
or substitute the SHA below.

```text
https://github.com/patrickmediodia/workflow-kit/archive/<SHA>.zip
```

Check that the release tag resolves to the approved SHA before using the tag ZIP.
If the tag is unavailable or differs, use the commit-pinned ZIP. Stop if the
approved SHA or a verifiable commit archive is unavailable.

Before extracting or running scripts, perform these checks with standard ZIP
utilities.

- Check readability with `unzip -t archive.zip` and the comment with
  `unzip -z archive.zip`. Any comment must match the SHA. Require it for a
  [local candidate](RELEASING.md#check-the-candidate).
- Inspect names and types with `unzip -Z1 archive.zip` and
  `unzip -Z -l archive.zip`. Require one enclosing directory with the exact
  regular files for the approved revision. See
  [expected source files](#expected-source-files).
  Reject duplicate paths, unexpected directories, symlinks and unsafe names
  such as absolute paths and traversal components (`..`).
- Extract to a new directory outside the project. Compare its root with a
  reference copy verified against the approved commit using `diff -r`. A
  matching ZIP comment is insufficient. Stop if verification is unavailable
  or contents differ.
- For a tag ZIP, repeat these checks with the commit-pinned ZIP in a separate
  directory and compare both extracted roots with `diff -r`. Root names
  and ZIP encoding may differ.

### Expected source files

Use the approved revision's file list, including hidden paths, or list the
regular files of the verified reference source with `find . -type f | sort`
from its root. Source ZIPs contain no Git history.

After extraction, the kit root contains `AGENTS.md`, `LICENSE`, `README.md`
and the following directories and contributor files.

- `docs/` contains the workflow index, ten modules under `docs/workflow/`,
  setup and contributor guidance.
- `scripts/` contains the adoption and release tools, contributor checks and
  monitor benchmarks under `scripts/monitor/benchmarks/`.
- `templates/` and `.github/` contain templates and contributor CI.
- `.codex/rules/` contains the project-scoped GitHub read permission rules.
- `adapters/` and `skills/` contain optional integrations.
- `src/workflow_kit/` contains the manager, state, persistence, reporting and
  monitoring packages, including a typing marker.
- `examples/monitor/` contains the monitor pilot walkthrough, script and
  runnable sample inputs.
- `tests/` contains package and contributor tests, including rejection-only
  monitor fixtures under `tests/tooling/fixtures/monitor/`.
- `pyproject.toml` and `uv.lock` define the Python package and contributor
  dependencies.

## Default files

For standalone installation and manual adoption, the entry and the following
guide files form a single set. Adopt them together at their original paths,
along with the license.

| Source | Project destination |
| --- | --- |
| [AGENTS.md](../AGENTS.md) | `AGENTS.md` |
| [docs/workflow.md](workflow.md) | `docs/workflow.md` |
| [docs/workflow/approvals.md](workflow/approvals.md) | `docs/workflow/approvals.md` |
| [docs/workflow/artifacts.md](workflow/artifacts.md) | `docs/workflow/artifacts.md` |
| [docs/workflow/delegation.md](workflow/delegation.md) | `docs/workflow/delegation.md` |
| [docs/workflow/implementation.md](workflow/implementation.md) | `docs/workflow/implementation.md` |
| [docs/workflow/planning.md](workflow/planning.md) | `docs/workflow/planning.md` |
| [docs/workflow/publication.md](workflow/publication.md) | `docs/workflow/publication.md` |
| [docs/workflow/review.md](workflow/review.md) | `docs/workflow/review.md` |
| [docs/workflow/risk.md](workflow/risk.md) | `docs/workflow/risk.md` |
| [docs/workflow/testing.md](workflow/testing.md) | `docs/workflow/testing.md` |
| [docs/workflow/verification.md](workflow/verification.md) | `docs/workflow/verification.md` |
| [LICENSE](../LICENSE) | `LICENSE.workflow-kit` |

Worker and GitHub templates and Codex GitHub read permissions are optional
selections. The Codex roles and skills are optional manual installations.
The remaining source files support distribution and development of Workflow
Kit itself. In particular,
`docs/RELEASING.md` and the kit's CI configuration are contributor guidance.

## Adopt selected files

[Init](../scripts/init.py) checks selected paths on every run. It reports
additions, identical files and conflicts. Preview writes nothing. With
`--apply`, a clean preflight allows exclusive creation of the missing
files and directories. Repeating a successful run changes nothing.

Any differing file, missing source, incompatible path type, symlink along
selected paths or destination inside the kit exits nonzero and blocks the
entire selection. Use literal, symlink-free paths including all ancestors.
Resolve conflicts using the listed sources. A hand-merged file may still
differ, so finish manually when retaining local adaptations.

Keep the source and target stable. If a destination appears after preflight
or an I/O failure interrupts application, the command exits nonzero and
reports additions including any possibly incomplete file. Inspect new files
and directories. Keep correct additions and retry after correcting the
problem, or undo only reviewed additions that remain unchanged. Remove a
confirmed incomplete new file before retrying.

Git initialization, staging, skill installation, role activation, permission
selection and publication are manual decisions.

## Manual adoption

Inspect source and destination paths, including links, parent directories and
existing files. Create the project directory if needed and initialize Git if
desired.

- Copy the entry and every guide file in the [default file list](#default-files)
  if absent. Merge guidance by hand where a destination already exists,
  preserving local rules, host controls, CI, human approvals and review
  policies. Check required links in the adopted guide within the project.
  Keep conflicting local documentation and update routes to it if needed.
- Copy [LICENSE](../LICENSE) as `LICENSE.workflow-kit` if absent. Preserve
  existing licenses. Merge any missing MIT copyright and permission notice
  into an existing `LICENSE.workflow-kit`.
- Optionally add [dispatch](../templates/dispatch.md),
  [handoff](../templates/handoff.md) and [review](../templates/review.md)
  at their original paths (`--templates`).
- Optionally add the GitHub [issue](../.github/ISSUE_TEMPLATE/task.md) and
  [pull request](../.github/pull_request_template.md) templates to the
  project's default branch (`--github`). Use your own project's workflows
  and checks.
- Optionally adopt the reviewed
  [Codex GitHub read permissions](INTEGRATIONS.md#optional-codex-github-read-permissions)
  at their original path (`--codex-github-reads`).

## Upgrade or roll back

This section applies to standalone and manual adoptions. For a managed
installation, follow
[switch releases or roll back](SETUP.md#switch-releases-or-roll-back).

Use a verified copy of the new kit and the recorded source revision of the
prior adoption. Back up the current project versions of selected files and
any local work before changing them. Record which paths already exist,
including local documentation under `docs/`.

1. Preview the new selection with the same optional flags you intend to use.
   Inspect every conflict and every proposed addition. A conflict blocks
   automatic application of the whole selection.
2. Compare the previously adopted source, current project files and new
   source. For a project with the former all-in-one AGENTS.md, migrate its
   shared procedure rules to the new index and modules and keep its
   project-specific instructions. For an entry from an earlier modular
   version, move detailed engineering principles, general coding requirements
   and reflection rules to their updated module sections, reconciling local
   additions there. Keep the entry headings as routes for existing references
   and [preserve local context](SETUP.md#customize-the-project-entry).
   Preserve stricter local rules, licenses, host restrictions, approval
   authorities and project checks. Merge conflicts manually, including
   conflicting content at the new paths.
3. Adopt the entry, index and all ten modules together. Reconcile any
   adopted templates, role instructions and local references to former
   AGENTS.md headings. Verify that the merged routes resolve and lead workers
   to the required procedures before the next assignment. Follow
   [review adoption](SETUP.md#review-adoption) and record the former and new
   revisions, edits and additions.

To roll back, use the recorded pre-upgrade versions and additions. Compare
with the current files to preserve subsequent unrelated edits. Restore the
prior versions of the entry, guide files and updated references together.
Remove only reviewed additions that remain unchanged and that the restored
guidance does not require. Inspect and reconcile any added file that has
since been edited before removing it. Preserve local content and license
notices, recheck the former workflow routes and record the rollback through
the established project process.

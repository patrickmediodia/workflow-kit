# Set up Workflow Kit

## Manage published releases

Use Git, uv and Python 3.14.x. Start with a verified checkout or source archive
containing the manager, outside the project that will adopt the guidance.
For trust and archive checks, see [download and check the archive](#download-and-check-the-archive).
Install the manager from that directory as an isolated tool. Replace the path
with the location of your verified source.

```sh
uv tool install --python 3.14 "/path/to/verified/kit"
workflow-kit --version
workflow-kit versions
```

The first version command identifies the installed manager package. The second
lists published stable releases of `patrickmediodia/workflow-kit`, newest
numeric version first. A release needs a maintainer-approved 40-character
commit SHA. The manager obtains it from the `Approved-Commit:` field in the
release notes, or from an explicit `--approved-commit` supplied by the user
from an approved release record. A version tag alone is insufficient.
The manager resolves the release tag to that commit and reads selected
regular files from the verified Git tree without executing release code.
Installing, updating and rolling back a release require access to GitHub.

Create the project directory first. From its root, preview and then apply the
installation.

```sh
workflow-kit init
workflow-kit init --apply
workflow-kit status
```

By default this selects the highest published stable version. To choose a
particular version, use `workflow-kit init --version v0.1.0`. If the release
record lacks the approval field, add
`--approved-commit '<approved full commit SHA>'` to both the preview and apply
commands. Substitute the actual approved SHA. If an explicit SHA conflicts
with the release record or an existing pin, the operation stops.

All project commands accept `--project "/path/to/project"` to use another
existing directory. Use literal paths with symlink-free ancestors. Every mutation
previews the affected paths by default. Add `--apply` after reviewing the
selection and file changes. Use the same explicit version and approved commit
when applying a previously reviewed selection. Conflicts and unsupported
release layouts stop the operation. Keep the project stable during inspection
and application.

The default installation contains these paths.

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

The root entry retains the project's own content and gains this block.

```markdown
<!-- workflow-kit:start -->
Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md).
<!-- workflow-kit:end -->
```

Keep project-specific instructions outside that block. The kit's internal
layout preserves the shared guidance and its relative links. Commit the
installed files, including the manifest, so a fresh clone can use the
guidance without the manager, Python or network access. The manifest records
the version, commit, components, owned paths and SHA-256 checksums, marker
ownership, and the preceding successful selection. Keep it with the files.
Check local modifications with `workflow-kit status`, which works offline.
Inspect the available update with `workflow-kit status --check`.

### Optional managed components

| Flag | Installed files |
| --- | --- |
| `--templates` | Worker dispatch, handoff and review templates under `.workflow-kit/templates/` |
| `--github` | Issue and pull request templates under `.github/` |
| `--codex` | All eight adapter roles under `.codex/agents/` |

Use these flags during `init`, `use` or an upgrade to a newer version.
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

### Switch releases or roll back

Review the installed state before changing it. Each command below previews
the proposed change. Repeat the selected command with `--apply` to write it.

```sh
workflow-kit status --check
workflow-kit upgrade
workflow-kit use v0.1.0
workflow-kit rollback
```

Upgrade selects the highest newer stable release. Use selects an exact
published version in either direction. Use the current version with explicit
component flags to change only those components. Rollback restores the
preceding successful version and component selection by fetching and
re-verifying its recorded pin. A successful rollback makes the formerly
current selection the new preceding selection. Reapplying an identical
selection leaves the installed files and history unchanged. Unavailable
releases or missing rollback history stop the operation.

Switching checks installed checksums and the root marker. Save and reconcile
local edits before switching. Preserve project-specific instructions in root
`AGENTS.md` or other project-owned files. If you need to customize shared
guidance directly, consider ejecting it into ordinary project ownership.

### Remove or eject the managed installation

Both exit operations work offline. First preview the desired operation and
review the paths.

```sh
workflow-kit uninstall
workflow-kit eject
```

- Uninstall removes unchanged managed files, ownership metadata and the
  marked root entry block. It preserves modified files, reports them, and
  leaves pre-existing and unknown content alone. A manager-created root entry
  is removed only if it would otherwise be empty. Review the retained files
  and repair any dangling references in remaining project guidance.
- Eject retains the installed guidance, license and integrations at the same
  paths, removes the manifest and replaces the root marker with its ordinary
  link. Edit those files as project-owned documentation afterwards. Eject
  requires all managed files to be present.

Repeat the chosen command with `--apply`. An edited, missing or ambiguous
root marker prevents automatic exit. Reconcile the marker and local edits by
hand. Review the resulting project and record the change.

For a manual equivalent, first save a project snapshot. With the manifest
from the last successful operation, identify the owned files, including
selected external templates and roles, and review them against their recorded
SHA-256 checksums. Use the fixed installation paths described above. For
uninstall, remove only the owned unchanged files and the exact managed block,
including the extra newline if the manifest's marker `separator` is true.
Remove the root entry only if the manifest records `root_created` and it is
otherwise empty. Retain modified files and all other content. For eject,
retain all content, remove only the marker delimiters and keep the ordinary
link intact. Verify that the guidance and integrations still resolve. In
either case, remove the ownership manifest after reconciling the paths and
remove only empty kit directories. Do not delete the entire kit directory
if it contains unknown or locally edited files. If the manifest is missing
or unreliable, establish ownership from a reviewed snapshot before deletion.

### Recover interrupted changes

An initial installation requires an absent `.workflow-kit/` directory.
Move or reconcile any existing unmanaged directory before installing, even
if the directory is empty.

If a process was interrupted, preserve the temporary journal at
`.workflow-kit.transaction/` in the project root. Stop the original process
before recovery.
POSIX hosts enforce mutual exclusion with a directory lock; on other hosts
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

### Migrate an existing installation

A previous copy-based adoption may contain project-owned instructions mixed
with shared guidance. The manager identifies likely older installs from
`LICENSE.workflow-kit` or recognizable `docs/workflow.md` content and blocks
installation while those signals remain. It cannot establish ownership
from names alone. The following procedure also applies to earlier customized
adoptions whose layout differs.

1. Record the prior source revision and optional components. Back up the
   project, including uncommitted and untracked work, in a snapshot outside
   the project. Use a verified copy of the prior source and the
   [standalone default files](#default-files) and optional component lists to
   compare the adopted files to their original bytes.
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
   Follow [review adoption](#review-adoption) with your actual project paths.
4. Review the resulting changes against the snapshot with the project
   maintainer and record the prior and new revisions and reconciled paths.

To reverse the migration, compare the snapshot and current state, preserve
any subsequent local edits, and reinstall the prior copied guidance and
integrations from the snapshot while removing only reviewed managed
additions. Restore the prior root entry and references together. Recheck the
workflow routes, retained local policy and license before recording the
rollback. This migration reversal differs from the manager's rollback of an
already managed release selection.

## Quick start

The standalone installer supports verified local sources and manual adoption.
For version management, follow [manage published releases](#manage-published-releases).

1. [Verify the source ZIP](#download-and-check-the-archive) or use a verified
   local candidate. Extract it outside your project.
2. Check that `python3 --version` reports Python 3.14.x. Preview, then apply
   from any directory, substituting the kit and project paths.

   ```sh
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github --apply
   ```

   The default selection includes the project entry, the complete modular
   workflow guide and the Workflow Kit license. See the
   [default file list](#default-files). Omit either optional flag to skip those
   templates. Codex projects can also select the
   [GitHub read permissions](#optional-codex-github-read-permissions).
   For conflicts or unsupported environments, follow
   [manual adoption](#manual-adoption) using standard file tools and ZIP
   utilities. To migrate an existing installation, follow
   [upgrade or roll back](#upgrade-or-roll-back).
3. For Python projects, run
   [formatting, linting, type checks and tests](workflow/implementation.md#python)
   locally and in blocking CI.
4. [Customize the project entry](#customize-the-project-entry), then
   [review the adoption](#review-adoption) before committing.

The command works offline with the Python standard library, including from a
renamed extracted kit directory without Git.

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
guide files form a single set. Adopt them
together at their original paths, along with the license.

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
The remaining source files
support distribution and development of Workflow Kit itself. In particular,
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
  [Codex GitHub read permissions](#optional-codex-github-read-permissions)
  at their original path (`--codex-github-reads`).

## Customize the project entry

Keep AGENTS.md a concise starting point for agents working in the project.
Add a project overview, the actual development and verification commands,
important local constraints, and links to relevant project documentation.
Keep detailed shared procedures in the installed workflow modules and use
the workflow index to select the required sections for the assignment.

For a managed installation, keep these additions in the root entry outside
the Workflow Kit marker. Follow its link to the bundled procedures. The
following integration guidance applies to standalone and manual adoption.

For an existing AGENTS.md, integrate the Workflow Kit entry with local
instructions by hand. Preserve stricter requirements and configured checks,
and keep the workflow, worker separation, approval and reflection routes.
Retain the provision for Workflow Kit contributor checks only when working
on Workflow Kit itself.

For example, an adopting repository could combine its local order API context,
commands and constraints with the shared working instructions and links below.
Use the project's actual commands and documentation paths.

```markdown
# Project instructions

## About this project

Order management API using Python, FastAPI and PostgreSQL.
Source lives in `src/`, tests in `tests/`, and architecture
decisions in `docs/architecture/`.

## Development commands

- Install dependencies — `uv sync --locked`
- Run tests — `uv run pytest`
- Check formatting — `uv run ruff format --check`
- Run lint — `uv run ruff check`
- Check types — `uv run mypy src tests`

## Working on this project

Follow project instructions, conventions and host requirements. Inspect
existing work and, when resuming, check the latest handoff against the
current revision. Answer questions directly when no change is requested.

For changes, the main agent orchestrates and separate fresh workers
execute each assigned step. The orchestrator checks gates and presents
decisions to designated humans for approval. Every participant must read
the [workflow index](docs/workflow.md) and the required sections for
their assignment before acting, including its new change and resume routes.

## Engineering principles

Follow the [engineering principles](docs/workflow/implementation.md#engineering-principles)
when designing, implementing or reviewing a change.

## Coding conventions

Follow the [coding conventions](docs/workflow/implementation.md#coding-conventions)
and applicable language guidance. Run required project checks before handoff.

## Project-specific constraints

- Use database migrations for schema changes.
- Keep business logic independent of FastAPI.
- Preserve backward compatibility for public API endpoints.
- Consult [architecture decisions](docs/architecture/) before changing
  architectural boundaries.

## Reflect at ticket completion

The host follows the [reflection procedure](docs/workflow/publication.md#reflection)
once per ticket after merge and any applicable deployment verification,
or immediately on an explicit "remember this" request.
```

## Review adoption

Review your coding agent's use of AGENTS.md and the workflow index. Follow
the index's routes for an assignment, a resumed change and an exception.
Confirm that the agent reads the applicable procedures and respects the
project's worker and approval rules. Optionally
configure [Codex roles](../adapters/codex/README.md), the
[verification skill](#optional-acceptance-verification-skill) or the
[review skills](#optional-review-skills) using files from the same verified
archive. Preserve existing role names, skills and settings. For existing work,
confirm that recorded human approval covers the current mandate before using
the delegated publication rules.

Inspect `git status --short`, `git diff` (for Git projects) and each new file.
Record the revision, selected files, adaptations, conflicts and outstanding
checks in your issue or existing work record. Review with your team and
commit through your established process. Follow the workflow index for
worker unavailability.

### Check assignment exchanges offline

Use a disposable work record and separate workers. Follow the host checks in
[delegation](workflow/delegation.md). No monitor installation is needed.
For example, assign a writer directly:

> Follow `docs/workflow/implementation.md` and the required reading in
> `docs/workflow.md`. Create `greeting.sh` so that `bash greeting.sh` prints
> hello followed by a newline. Change only that script. Let me know the outcome
> and how you checked it.

A possible conversational reply is:

> Created greeting.sh. Running bash greeting.sh prints hello followed by a
> newline. The script is ready for review.

The orchestrator verifies the delivering session against the recorded attempt,
inspects the script, runs the check independently, and records the result and
current revision before accepting the step. Then use
[the dispatch template](../templates/dispatch.md) to brief a separate read-only
reviewer. Assign AC-001 (the script prints hello followed by a newline), the
current script and evidence, and require independent review of that criterion
without editing files. A possible Markdown handoff is:

> **Approved.** AC-001 passes. I inspected `greeting.sh` and ran
> `bash greeting.sh`; it prints exactly hello and a newline. No findings.
> The change remains lightweight because it is small and reversible.

Also try replies reporting a blocker (e.g. the script was inaccessible) or
a decision needed (e.g. the expected greeting is ambiguous). Neither completes
the assigned step. Try an unavailable artifact, a modified script, a reply
from a different session or an old attempt after reassignment. The
orchestrator leaves acceptance pending in each case and renews any affected
acceptance. Retain the actual replies, assignment bindings, evidence and
decisions in the work record. Review verdicts and acceptance of worker steps
remain distinct from final human approval.

If you're reviewing test coverage, see [Choosing tests](workflow/testing.md#where-to-start).

## Upgrade or roll back

This section applies to standalone and manual adoptions. For a managed
installation, follow [switch releases or roll back](#switch-releases-or-roll-back).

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
   and [preserve local context](#customize-the-project-entry).
   Preserve stricter local rules, licenses, host restrictions, approval
   authorities and project checks. Merge conflicts manually, including
   conflicting content at the new paths.
3. Adopt the entry, index and all ten modules together. Reconcile any
   adopted templates, role instructions and local references to former
   AGENTS.md headings. Verify that the merged routes resolve and lead workers
   to the required procedures before the next assignment. Follow
   [review adoption](#review-adoption) and record the former and new
   revisions, edits and additions.

To roll back, use the recorded pre-upgrade versions and additions. Compare
with the current files to preserve subsequent unrelated edits. Restore the
prior versions of the entry, guide files and updated references together.
Remove only reviewed additions that remain unchanged and that the restored
guidance does not require. Inspect and reconcile any added file that has
since been edited before removing it. Preserve local content and license
notices, recheck the former workflow routes and record the rollback through
the established project process.

## Optional Codex GitHub read permissions

The kit includes a [project rules file](../.codex/rules/workflow-kit-github-reads.rules)
for Codex hosts that support trusted project rules. Codex can run matching
commands outside the sandbox without requesting permission each time.
The allowed command prefixes are

- `gh issue view`, `gh issue list`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`
- `gh repo view`
- `gh run view`, `gh run list`
- `gh release list`, `gh release view`
- `gh label list`
- `gh workflow list`

Codex matches these prefixes at the start of the command and permits
additional arguments. They can select any repository accessible to the
user's GitHub credentials, including private repositories, and can use
supported options such as `--log` and `--web`. The rules grant no permissions
for other command prefixes, including `gh api`, Git commands and GitHub
writes. Existing host restrictions, more restrictive rules, project trust
and the workflow's formal approvals still apply. See
[Codex rules](https://developers.openai.com/codex/rules/) for host compatibility
and matching behavior.

1. Have the project maintainer review and approve the rules and their scope.
   Workflow Kit itself tracks the rules at the active project path, so a
   trusted checkout may load them on restart. For a consumer project, use the
   verified source to preview and apply the explicit selection.

   ```sh
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads --apply
   ```

   The flag includes the policy alongside the default files. The default
   selection, `--github` and `--templates` by themselves leave permissions
   as they are. If the project has customized files that block the selection,
   manually copy just the reviewed rules file to
   `.codex/rules/workflow-kit-github-reads.rules` in the project. Check every
   path component for symlinks and preserve existing rules, config and
   credentials. Reconcile a differing file at the destination by hand.
2. From the destination project, inspect the policy with the installed Codex
   CLI. The following command checks the rule without performing the GitHub
   operation.

   ```sh
   codex --version
   codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr view 119
   codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr merge 119
   ```

   The first policy result should match an `allow` rule, and the second
   should have no match from this file. Confirm the other listed reads and
   representative excluded commands and check any additional applicable rules.
3. Review the new or changed file with the project maintainer and record the
   source revision. Restart Codex in the already trusted project and check a
   routine authorized read. Preserve the project's existing trust decision.
   Local computer access with Work Cloud uses managed command rules in
   Agent Security. That host may not load project rules files. Work Cloud
   containers use their existing policies. Some hosts may still prompt.

For updates, compare the previously adopted rules file with the current
project copy and the new verified source. Review and merge the selected
changes using the project's established process. To roll back, remove only
the reviewed added rules file or restore its prior version, preserving
unrelated local changes. Restart Codex and check the resulting policy.

## Optional local monitor

For live reporting and the optional terminal viewer on Linux, use a separate
Workflow Kit checkout pinned to the approved revision, or keep the verified
source archive extracted outside your project. These tools require uv and
Python 3.14. Follow the [monitor guide](monitor.md) for installation,
state-root configuration, the reporting contract and worker dispatch. Keep
the package and its state outside the project adopting the guidance.
Use the same approved revision for the guidance, templates and reporting tools.
Projects can adopt the workflow guide and coordinate work using their existing
host work record without installing these tools. Hosts that adopt live reporting
can publish and verify progress without running a viewer.
When switching from an incompatible revision, follow the monitor guide’s
[cutover and rollback instructions](monitor.md#recovery-and-rollback).

## Optional acceptance-verification skill

Manually copy [skills/verify-acceptance](../skills/verify-acceptance/) into
your project's `.agents/skills/verify-acceptance/`, including
`agents/openai.yaml`. Merge with local files and settings by hand. See the
[Codex skill documentation](https://developers.openai.com/codex/skills).

Explicitly request `$verify-acceptance` with the agreed issue or work record,
change and evidence. It reports story mappings, criterion and invariant
results and outstanding checks. Implicit selection is disabled where
supported. Custom roles are optional.

To remove the skill, remove its reviewed additions and restore any prior
files or settings changed for it. The
[workflow rules](workflow.md) apply with or without the skill.

## Optional review skills

Choose either or both skills and manually copy their entire directories from
the same verified archive into your project's skill directory. For Codex,
use the following source and destination paths.

| Source | Project destination |
| --- | --- |
| [skills/review-overview](../skills/review-overview/) | `.agents/skills/review-overview/` |
| [skills/review-artifact](../skills/review-artifact/) | `.agents/skills/review-artifact/` |

Include each skill's `agents/openai.yaml` for Codex and the bundled
[review brief template](../skills/review-artifact/assets/review.md) for
`review-artifact`. Inspect paths and merge existing files and settings by
hand, preserving local rules and other skills. For other hosts, use their
documented skill location and invocation method.

- Explicitly request `$review-overview` with the agreed issue or existing
  work record, plan, assigned review scope, change and current evidence.
  It returns a plain-language benefit and short overview by default. Ask
  directly for component and interface detail or an end-to-end walkthrough
  when you need more depth. Independent review confidentiality applies
  throughout.
- Explicitly request `$review-artifact` with the agreed issue or existing
  work record, plan, reviewed revision, implementation handoff, check
  results and required review reports, plus synthesis where required. It
  returns a human-facing decision brief with the requested decision, attention
  items, outcome, readiness and recommendation visible first, followed by the
  plain-language benefit, overview, component detail and end-to-end walkthrough
  as applicable. Supply any existing brief with
  its previous human decisions when requesting a refresh.

Both skills can be used without custom roles. Implicit selection is disabled
where supported. Init's normal file selection does not install these skills.
The [workflow rules](workflow.md) and local approval and publication gates
apply with or without them.

To remove either skill, remove only its reviewed additions and restore
any prior files or settings changed for it. Preserve existing project
guidance, skills and any recorded human decisions.

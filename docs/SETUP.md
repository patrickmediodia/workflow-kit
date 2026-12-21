# Set up Workflow Kit

## Quick start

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
   templates. For conflicts or unsupported environments, follow
   [manual adoption](#manual-adoption) using standard file tools and ZIP
   utilities. To migrate an existing installation, follow
   [upgrade or roll back](#upgrade-or-roll-back).
3. [Review the adoption](#review-adoption) before committing.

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
  expected regular files. Reject duplicate paths, unexpected directories,
  symlinks and unsafe names such as absolute paths and traversal components
  (`..`).
- Extract to a new directory outside the project. Compare its root with a
  reference copy verified against the approved commit using `diff -r`. A
  matching ZIP comment is insufficient. Stop if verification is unavailable
  or contents differ.
- For a tag ZIP, repeat these checks with the commit-pinned ZIP in a separate
  directory and compare both extracted roots with `diff -r`. Root names
  and ZIP encoding may differ.

### Expected source files

Use this inventory for the revision containing this guide. For another
release, use its approved file list. List the extracted files, including
hidden paths, with `find . -type f | sort` from inside the root. Source ZIPs
contain no Git history.

```text
.github/ISSUE_TEMPLATE/task.md
.github/pull_request_template.md
.github/workflows/checks.yml
.github/workflows/release.yml
AGENTS.md
LICENSE
README.md
adapters/codex/README.md
adapters/codex/agents/implementer.toml
adapters/codex/agents/planner.toml
adapters/codex/agents/reviewer.toml
adapters/codex/config.example.toml
docs/RELEASING.md
docs/SETUP.md
docs/workflow.md
docs/workflow/approvals.md
docs/workflow/artifacts.md
docs/workflow/delegation.md
docs/workflow/implementation.md
docs/workflow/planning.md
docs/workflow/publication.md
docs/workflow/review.md
docs/workflow/risk.md
docs/workflow/verification.md
pyproject.toml
scripts/__init__.py
scripts/ci/__init__.py
scripts/ci/check-static.sh
scripts/ci/check_shell.py
scripts/ci/pylint_imports.py
scripts/init.py
scripts/package.py
scripts/verify_release.py
skills/review-artifact/SKILL.md
skills/review-artifact/agents/openai.yaml
skills/review-artifact/assets/review.md
skills/review-overview/SKILL.md
skills/review-overview/agents/openai.yaml
skills/verify-acceptance/SKILL.md
skills/verify-acceptance/agents/openai.yaml
templates/dispatch.md
templates/handoff.md
templates/review.md
tests/release/test_init.py
tests/release/test_package.py
tests/release/test_release.py
tests/tooling/test_imports.py
tests/tooling/test_shell.py
uv.lock
```

## Default files

The entry and the following guide files form a single set. Adopt them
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
| [docs/workflow/verification.md](workflow/verification.md) | `docs/workflow/verification.md` |
| [LICENSE](../LICENSE) | `LICENSE.workflow-kit` |

Worker and GitHub templates are optional selections. The Codex adapter
and skills are optional manual installations. The remaining source files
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

Git initialization, staging, skill installation, role activation and
publication are manual decisions.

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
commit through your established process. Without sub-agents, arrange separate
manual worker handoffs or keep affected steps pending.

## Upgrade or roll back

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
   project-specific instructions. Preserve stricter local rules, licenses,
   host restrictions, approval authorities and project checks. Merge
   conflicts manually, including conflicting content at the new paths.
3. Adopt the entry, index and all nine modules together. Reconcile any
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
  It returns a short introduction for the reviewer and preserves independent
  review confidentiality.
- Explicitly request `$review-artifact` with the agreed issue or existing
  work record, plan, reviewed revision, implementation handoff, check
  results and required review reports, plus synthesis where required. It
  returns a human-facing decision brief. Supply any existing brief with
  its previous human decisions when requesting a refresh.

Both skills can be used without custom roles. Implicit selection is disabled
where supported. Init's normal file selection does not install these skills.
The [workflow rules](workflow.md) and local approval and publication gates
apply with or without them.

To remove either skill, remove only its reviewed additions and restore
any prior files or settings changed for it. Preserve existing project
guidance, skills and any recorded human decisions.

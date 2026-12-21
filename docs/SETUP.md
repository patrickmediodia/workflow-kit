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

   The default files are AGENTS.md and LICENSE.workflow-kit. Omit either
   optional flag to skip those templates. For conflicts or
   unsupported environments, follow [manual adoption](#manual-adoption) using
   standard file tools and ZIP utilities.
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
.gitignore
.python-version
AGENTS.md
LICENSE
README.md
adapters/codex/README.md
adapters/codex/agents/implementer.toml
adapters/codex/agents/planner.toml
adapters/codex/agents/reviewer.toml
adapters/codex/config.example.toml
benchmarks/observe.py
benchmarks/run.py
docs/RELEASING.md
docs/SETUP.md
docs/monitor.md
examples/monitor-pilot.md
examples/offline-exchange.sh
pyproject.toml
scripts/__init__.py
scripts/ci/__init__.py
scripts/ci/check-static.sh
scripts/ci/pylint_imports.py
scripts/init.py
scripts/monitor_pilot.py
scripts/package.py
scripts/verify_release.py
skills/verify-acceptance/SKILL.md
skills/verify-acceptance/agents/openai.yaml
src/workflow_monitor/__init__.py
src/workflow_monitor/__main__.py
src/workflow_monitor/host.py
src/workflow_monitor/monitor.py
src/workflow_monitor/py.typed
src/workflow_monitor/report.py
src/workflow_monitor/state.py
src/workflow_monitor/storage.py
src/workflow_monitor/ui.py
src/workflow_monitor/writer.py
templates/dispatch.md
templates/handoff.md
templates/review.md
tests/release/test_init.py
tests/release/test_package.py
tests/release/test_release.py
tests/test_monitor.py
tests/test_observer.py
tests/test_state.py
tests/test_storage_properties.py
tests/test_ui.py
tests/test_writer.py
tests/tooling/test_benchmark_reader.py
tests/tooling/test_imports.py
uv.lock
```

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

- Copy [AGENTS.md](../AGENTS.md) if absent. Otherwise merge its guidance by
  hand, preserving local rules, host controls, CI, human approvals and review
  policies.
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

Review your coding agent's use of AGENTS.md and delegation. Optionally
configure [Codex roles](../adapters/codex/README.md) or the
[verification skill](#optional-acceptance-verification-skill) using files
from the same verified archive. Preserve existing role names, skills and
settings. For existing work, confirm that recorded human approval covers the
current mandate before using the delegated publication rules.

Inspect `git status --short`, `git diff` (for Git projects) and each new file.
Record the revision, selected files, adaptations, conflicts and outstanding
checks in your issue or existing work record. Review with your team and
commit through your established process. Without sub-agents, arrange separate
manual worker handoffs or keep affected steps pending.

### Check assignment exchanges offline

Use a disposable work record and inspect a direct exchange and a template-based
exchange. No monitor installation or state directory is needed. For example,
define parent `docs`, title "Usage guide", outcome "Readers can run the
command", completion criterion "Example command succeeds". Record child
`write` ("Write example") and its dependent child `check` ("Verify example")
before dispatch and use a fresh worker for each.

Direct dispatch and reply:

- Dispatch: run `demo`, parent `docs` ("Usage guide", readers can run the
  command, example command succeeds), task `write` ("Write example", document
  a working command), assignment `write-1`, revision 1. Owner Writer, role
  implementer. Inputs: command specification. Dependencies: none. Expected
  evidence: changed guide and example output. Constraint: edit guide only.
- Reply: run `demo`, parent `docs` ("Usage guide", readers can run the
  command, example command succeeds), task `write` ("Write example", document
  a working command), assignment `write-1`, revision 1. Owner Writer, role
  implementer. Inputs: command specification. Dependencies: none. Expected
  evidence: changed guide and example output. Constraint: edit guide only.
  Completed. Worker settings: Unverified. Results: guide revision abc123,
  example exits 0. No outstanding work.

Compare all five identity fields with the work record. Inspect the changed guide
and command output before accepting the result and unblocking its verification
task. A revision or exit code in the reply alone is insufficient evidence.

Use the same assignment fields in a template-based exchange using
[dispatch](../templates/dispatch.md) and [review](../templates/review.md).

| Field | Dispatch | Reply |
| --- | --- | --- |
| Run ID | demo | demo |
| Parent ID and title | docs, Usage guide | docs, Usage guide |
| Parent outcome | Readers can run the command | Readers can run the command |
| Parent completion criteria | Example command succeeds | Example command succeeds |
| Task ID and title | check, Verify example | check, Verify example |
| Task objective | Independently verify example | Independently verify example |
| Assignment ID and revision | check-1, 1 | check-1, 1 |
| Owner | Reviewer | Reviewer |
| Role | reviewer | reviewer |
| Inputs | Guide revision abc123, command specification | Guide revision abc123, command specification |
| Dependencies | write (confirmed met) | write (confirmed met) |
| Expected evidence | Command output and verdict | Command output and verdict |
| Constraints | Read-only, independent | Read-only, independent |

Fill the remaining applicable dispatch and review fields. For live reporting
disabled, omit the live reporting fields. A fresh worker can use this full
context after restart.

Change only the reply's parent ID to `other`. Even if the review has an
approved verdict and valid command output, keep acceptance pending because
the reply identity differs from the current assignment. If the orchestrator
needs a retry, record `check-2`, revision 2, under the same parent and task,
and reject replies for `check-1`. Keep human approvals and recorded
acceptance separate from worker outcomes.

## Optional local monitor

To adopt live reporting and the read-only terminal viewer on Linux, use a
separate Workflow Kit checkout pinned to the approved revision, or keep the
verified source archive extracted outside your project. The monitor requires
uv and Python 3.14. Follow the [monitor guide](monitor.md) for installation,
state-root configuration, the reporting contract and worker dispatch. Keep
the monitor package and its state outside the project adopting the guidance.
Use the same approved revision for the guidance, templates and reporting tools.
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
[workflow rules](../AGENTS.md) apply with or without the skill.

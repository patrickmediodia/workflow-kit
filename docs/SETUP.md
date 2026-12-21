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

   The default files are AGENTS.md, LICENSE.workflow-kit, the standalone
   scripts/workflow_handoff.py result helper and the authoritative
   schemas/handoff.schema.json result schema with the five JSON examples in
   examples/handoffs/. Omit either optional flag to skip those templates. For conflicts or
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
examples/check_reply.py
examples/handoffs/blocked-review.json
examples/handoffs/blocked.json
examples/handoffs/completed.json
examples/handoffs/needs-decision.json
examples/handoffs/review.json
examples/monitor-fixtures/duplicate-fields.json
examples/monitor-fixtures/manifest.json
examples/monitor-fixtures/missing-blockers.json
examples/monitor-fixtures/missing-evidence.json
examples/monitor-fixtures/missing-summary.json
examples/monitor-fixtures/multiple-objects.json
examples/monitor-fixtures/report.json
examples/monitor-fixtures/review-approved.json
examples/monitor-fixtures/review-changes-requested.json
examples/monitor-fixtures/review-missing-criterion.json
examples/monitor-fixtures/review-missing-verdict.json
examples/monitor-fixtures/review-wrong-criterion.json
examples/monitor-fixtures/review-wrong-evidence.json
examples/monitor-fixtures/start.json
examples/monitor-fixtures/write-completed.json
examples/monitor-pilot.md
examples/offline_exchange.py
pyproject.toml
schemas/handoff.schema.json
scripts/__init__.py
scripts/ci/__init__.py
scripts/ci/check-static.sh
scripts/ci/check_shell.py
scripts/ci/pylint_imports.py
scripts/init.py
scripts/monitor_pilot.py
scripts/package.py
scripts/verify_release.py
skills/review-artifact/SKILL.md
skills/review-artifact/agents/openai.yaml
skills/review-artifact/assets/review.md
skills/review-overview/SKILL.md
skills/review-overview/agents/openai.yaml
skills/verify-acceptance/SKILL.md
skills/verify-acceptance/agents/openai.yaml
src/workflow_monitor/__init__.py
src/workflow_monitor/__main__.py
src/workflow_monitor/handoff.py
src/workflow_monitor/host.py
src/workflow_monitor/monitor.py
src/workflow_monitor/narrative.py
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
tests/tooling/test_handoff.py
tests/tooling/test_handoff_install.py
tests/tooling/test_handoff_schema.py
tests/tooling/test_imports.py
tests/tooling/test_monitor_pilot.py
tests/tooling/test_shell.py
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
- Copy [the standalone result helper](../src/workflow_monitor/handoff.py)
  as `scripts/workflow_handoff.py` and copy
  [the result schema](../schemas/handoff.schema.json) to
  `schemas/handoff.schema.json`. The helper requires only standard Python.
  Copy all five [sample JSON replies](../examples/handoffs/) to their
  original paths. Keep the schema, helper and examples from the same verified
  revision.
- Optionally add [dispatch](../templates/dispatch.md),
  [handoff](../templates/handoff.md) and [review](../templates/review.md)
  at their original paths (`--templates`).
- Optionally add the GitHub [issue](../.github/ISSUE_TEMPLATE/task.md) and
  [pull request](../.github/pull_request_template.md) templates to the
  project's default branch (`--github`). Use your own project's workflows
  and checks.

## Review adoption

Review your coding agent's use of AGENTS.md and delegation. Optionally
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

### Check assignment exchanges offline

Use a disposable work record and separate workers for a direct exchange and
a template-based exchange. No monitor installation or state directory is
needed. An example of a concise direct dispatch is:

> Create greeting.sh so that bash greeting.sh prints hello. Edit only that
> file. Return one JSON object using `schemas/handoff.schema.json`. See
> `examples/handoffs/completed.json` for the expected command evidence.

See the corresponding [Completed reply](../examples/handoffs/completed.json),
[Blocked reply](../examples/handoffs/blocked.json) and
[Needs decision reply](../examples/handoffs/needs-decision.json). Review
examples include the [approved review](../examples/handoffs/review.json) and
[blocked review](../examples/handoffs/blocked-review.json). The default
adoption includes these samples. Templates link to the same files.

The host records the assignment UUID4, worker session and sender before
dispatch. It resolves the assignment against the trusted session or envelope
before validating the worker's reply. For example, from an adopted project,
the following command renders the completed sample using fixed
example assignment context:

```sh
python3 scripts/workflow_handoff.py examples/handoffs/completed.json \
  --assignment-id 8383b201-26be-4c91-8ba6-c824c0f39a90 \
  --task-id write --role implementer --revision 1 --settings Unverified
```

For real replies, supply the actual trusted context. For reviews, also pass
`--review` and `--criterion` for each assigned criterion. The host retains
raw replies and independently inspects current evidence before accepting work.

Run the [Python exchange example](../examples/offline_exchange.py) from the
kit checkout or extracted archive:

```sh
python3 examples/offline_exchange.py
```

The example needs Bash and standard Python, with no monitor or agent host.
Inspect the retained private temporary directory for the work record, messages,
manual envelopes, results from the supplied JSON samples and actual command
outputs. The example invokes [check_reply.py](../examples/check_reply.py) in
fresh processes to check the envelopes, validate replies with the shared helper
and inspect completion evidence. Reinspection marks acceptance pending until
the host verifies the retained reply and current evidence again. Review dispatch
and acceptance both recheck the writer's accepted evidence. It also exercises
alternative valid replies,
malformed results, missing or misbound envelopes and reassignment with a blocked
review. The latest recheck and human approval remain pending. Use the same
exercise with real separate workers and record their actual session bindings,
settings evidence and review results.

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
The [workflow rules](../AGENTS.md) and local approval and publication gates
apply with or without them.

To remove either skill, remove only its reviewed additions and restore
any prior files or settings changed for it. Preserve existing project
guidance, skills and any recorded human decisions.

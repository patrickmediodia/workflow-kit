# Set up Workflow Kit

Check how your coding agent uses [AGENTS.md](AGENTS.md) and delegates work.
To adopt the guidance and templates, you need Git, `unzip` and standard file
tools. No installer, Python toolchain or active Codex configuration is required.
The local monitor is optional and has its own setup requirements.

## Download and check the archive

Download the source ZIP for an approved release from
[GitHub](https://github.com/patrickmediodia/workflow-kit/releases). For example,
once v0.1.0 is published, its [tag ZIP](https://github.com/patrickmediodia/workflow-kit/archive/refs/tags/v0.1.0.zip)
will be available.

Obtain the full 40-character release commit SHA from the maintainer's approved
release record and record it in your project's work record. Check that the tag
on GitHub resolves to this commit. You can download that exact revision by
replacing `<SHA>` in the following URL with the recorded full commit SHA.

```text
https://github.com/patrickmediodia/workflow-kit/archive/<SHA>.zip
```

Use this commit URL directly if the tag is unavailable or points elsewhere.
If the expected SHA is unknown or the commit archive cannot be obtained and
verified, stop. A branch tip may change between downloads.

Before changing your project, test the ZIP for readability (for example,
`unzip -t archive.zip`). Display its archive comment with
`unzip -z archive.zip` and compare the comment with the approved full commit
SHA, including when downloading directly by commit SHA. If a comment is
present and differs from the approved SHA, stop. This comment can be changed
independently of the contents and therefore cannot guarantee their integrity.

Extract the ZIP in a new directory outside your project. Check that the
extracted directory contains exactly the expected files, including the hidden
`.github/` paths. This inventory applies to the source revision containing this
guide. For another release, use its own approved file list.

### Expected source files

```text
.github/ISSUE_TEMPLATE/task.md
.github/pull_request_template.md
.github/workflows/checks.yml
.gitignore
.python-version
AGENTS.md
LICENSE
README.md
RELEASING.md
SETUP.md
adapters/codex/README.md
adapters/codex/agents/implementer.toml
adapters/codex/agents/planner.toml
adapters/codex/agents/reviewer.toml
adapters/codex/config.example.toml
benchmarks/observe.py
benchmarks/run.py
docs/monitor.md
pyproject.toml
skills/verify-acceptance/SKILL.md
skills/verify-acceptance/agents/openai.yaml
src/workflow_monitor/__init__.py
src/workflow_monitor/__main__.py
src/workflow_monitor/monitor.py
src/workflow_monitor/py.typed
src/workflow_monitor/report.py
src/workflow_monitor/state.py
src/workflow_monitor/storage.py
src/workflow_monitor/ui.py
templates/dispatch.md
templates/handoff.md
templates/review.md
tests/test_monitor.py
tests/test_state.py
tests/test_ui.py
uv.lock
```

List the files including hidden paths with `find . -type f | sort` from inside
the extracted directory. The source ZIP includes the guidance, templates,
optional monitor package, dependency configuration, tests, benchmarks and CI
checks. It includes no Git history. If the archive has no revision comment,
obtain a reference copy of the source files that the maintainer has verified
against the approved commit.
Compare the extracted root with the reference root using `diff -r`. Stop if
that reference is unavailable or the contents differ.

If using the tag ZIP, also download and extract the commit-pinned ZIP in a
separate directory, check it using the same steps, and compare the two
extracted roots with `diff -r`. Compare extracted file contents because
GitHub's compression and archive directory names can change. If a check fails,
a required file is missing or the revision does not match, stop until you have
verified the intended archive. Use only the verified files for adoption.

## Adopt selected files

1. Initialize Git only if the project has no repository. Copy `AGENTS.md` into
   a new or existing project if absent. Otherwise merge its guidance by hand.
   Preserve project-specific rules, host controls, CI, human approvals and
   review policies.
2. Preserve the project's license. Copy the kit's `LICENSE` as
   `LICENSE.workflow-kit` if absent. If it already exists, keep its contents and
   add any missing MIT copyright and permission notice.
3. Add any optional templates you need at their original paths.
   - [Dispatch](templates/dispatch.md), [handoff](templates/handoff.md) and
     [review](templates/review.md) for coordinating workers.
   - [Issue](.github/ISSUE_TEMPLATE/task.md) and
     [pull request](.github/pull_request_template.md) templates for GitHub,
     which should be added to your project's default branch.
4. For Codex, optionally follow the [role adapter](adapters/codex/README.md) or
   [acceptance-verification skill](#optional-acceptance-verification-skill)
   instructions. Use the files from the same verified archive. Preserve
   existing role names, skill files and project settings when integrating
   them.
5. Inspect each destination before copying. Resolve conflicts by hand and
   limit changes to the selected files. Run `git status --short` and `git diff`
   to inspect tracked changes, and review the contents of each new file.
   Record the revision, selected files, local adaptations, conflicts and
   unresolved checks. Review the changes with your team and commit through
   your established process.

Without GitHub, use your existing work record. Without sub-agents, arrange
manual handoffs to separate workers or keep affected steps pending. Adopting
the guidance alone does not require installing the monitor or adopting the
local reporting contract.

## Optional local monitor

To adopt live reporting and the read-only terminal viewer on Linux, use a
separate Workflow Kit checkout pinned to the approved revision, or keep the
verified source archive extracted outside your project. The monitor requires
uv and Python 3.14. Follow the [monitor guide](docs/monitor.md) for installation,
state-root configuration, the reporting contract and worker dispatch. Keep
the monitor package and its state outside the project adopting the guidance.

## Optional acceptance-verification skill

To opt in with Codex, manually copy [skills/verify-acceptance](skills/verify-acceptance/)
into your project's `.agents/skills/verify-acceptance/`, including its
`agents/openai.yaml`. Preserve existing skill files and settings when resolving
conflicts. See the [Codex skill documentation](https://developers.openai.com/codex/skills)
for discovery and invocation support.

In a Codex session, explicitly request `$verify-acceptance` with the agreed
issue or work record, change and verification evidence. The skill reports
story mappings, criterion and invariant results, and outstanding checks. Its
invocation policy disables implicit selection where supported. Custom agent
roles are optional.

To remove the skill, remove the files added during adoption and restore any
prior files or settings changed for it. The workflow, templates, independent
reviews and approval requirements continue to apply whether the skill is
available or absent.

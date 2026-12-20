# Set up Workflow Kit

Check how your coding agent uses [AGENTS.md](AGENTS.md) and delegates work.

## Quick start

1. [Download and verify](#download-and-check-the-archive) the approved source
   ZIP or use a verified local candidate. Extract it outside your project.
2. Use Python 3.14.x and check that `python3 --version` reports that version.
   Run the following commands from any directory, substituting the verified
   kit and project paths. Review the preview before applying.

   ```sh
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --templates --github --apply
   ```

   Omit either optional flag to skip those templates. See
   [command behavior](#adopt-selected-files). Use
   [manual adoption](#manual-adoption) if conflicts arise, Python 3.14.x is
   unavailable or your platform cannot support the path checks.
3. [Review the resulting changes](#review-adoption) and commit through your
   established process.

The command requires only the Python 3.14 standard library and works offline,
including from a renamed extracted kit directory and without Git.
Manual adoption uses standard file tools and ZIP utilities.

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

Before changing your project or running any extracted scripts, check the ZIP
using standard tools such as `unzip -t archive.zip` for readability and
`unzip -z archive.zip` for its comment. Any comment must match the approved SHA.
A matching comment alone cannot establish file integrity. A local candidate
from [package.py](RELEASING.md#check-the-candidate) must have that comment.

Inspect member names and types (for example, `unzip -Z1 archive.zip` and
`unzip -Z -l archive.zip`). Require one enclosing directory with exactly the
expected regular files. Reject duplicate paths, unexpected directories, links,
and unsafe paths such as absolute paths or traversal components (`..`).
Extract into a new directory outside the project. Compare the extracted root
with a reference copy that the maintainer has verified against the approved
commit, using `diff -r`. Stop if verification is unavailable or the contents
differ.

If using the tag ZIP, also download and extract the commit-pinned ZIP in a
separate directory, check it using the same steps and compare the extracted
roots with `diff -r`. Compare contents because enclosing directory names and
ZIP encoding can vary.

### Expected source files

Use this inventory for the source revision containing this guide. For another
release, use its own approved file list.

```text
.github/ISSUE_TEMPLATE/task.md
.github/pull_request_template.md
.github/workflows/checks.yml
.github/workflows/release.yml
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
pyproject.toml
scripts/__init__.py
scripts/init.py
scripts/package.py
scripts/verify_release.py
skills/verify-acceptance/SKILL.md
skills/verify-acceptance/agents/openai.yaml
templates/dispatch.md
templates/handoff.md
templates/review.md
tests/release/test_init.py
tests/release/test_package.py
tests/release/test_release.py
tests/tooling/test_imports.py
tools/__init__.py
tools/check_imports.py
uv.lock
```

List extracted files including hidden paths with `find . -type f | sort` from
inside the extracted directory. The source ZIP includes no Git history.

## Adopt selected files

The init command previews or adds `AGENTS.md` and `LICENSE.workflow-kit`
(copied from the kit's LICENSE). The `--templates` flag includes the three
worker templates. The `--github` flag includes only the issue and pull request
templates for adoption on the project's default branch.

Each invocation checks selected sources and destinations. It reports missing
destinations as additions and skips byte-identical files successfully.
Preview writes nothing. With `--apply`, it creates missing directories and
files exclusively after a clean preflight. Repeating a successful run
changes nothing.

Any differing file blocks the entire selection in both preview and apply.
Missing sources, incompatible path types, symbolic links along selected paths
and destinations inside the kit also cause failures. The command exits nonzero
and reports the problems. Resolve conflicts by hand using the listed sources.
A hand-merged file that still differs remains a conflict, so complete the
selection manually if you retain local adaptations.

Use literal paths without symlinks, including every ancestor directory of the
kit and project. The checks inspect current filesystem state. Keep the kit and
target stable while the command runs. Avoid concurrent edits or directory moves.
If a new destination appears after preflight or an I/O error interrupts
application, the command stops with a nonzero exit and lists
additions already made, including any potentially incomplete file. Inspect
these files and newly created directories. Keep correct additions and retry
after resolving the problem, or undo only reviewed additions that remain
unchanged. Remove a confirmed incomplete new file before retrying.

The command does not initialize Git, stage changes, install skills, activate
roles, download files or publish anything.

## Manual adoption

Inspect the source and destination paths before copying, including links,
parent directories and matching files. Keep the project stable during adoption.
Create the project directory if needed and initialize Git if desired.

- Copy `AGENTS.md` if absent. Otherwise merge its guidance by hand, preserving
  project-specific rules, host controls, CI, human approvals and review policies.
- Copy the kit's `LICENSE` as `LICENSE.workflow-kit` if absent. Preserve the
  project's license. If `LICENSE.workflow-kit` exists, keep its contents and
  add any missing MIT copyright and permission notice.
- Add selected [dispatch](templates/dispatch.md), [handoff](templates/handoff.md)
  and [review](templates/review.md) templates at their original paths.
- For GitHub, add the [issue](.github/ISSUE_TEMPLATE/task.md) and
  [pull request](.github/pull_request_template.md) templates on your project's
  default branch. Leave the kit's contributor and release workflows in the
  source kit. Use your project's configured checks.

## Review adoption

Optionally follow the [Codex role adapter](adapters/codex/README.md) or
[acceptance-verification skill](#optional-acceptance-verification-skill)
instructions. Preserve local role names, skill files and settings. Use the
files from the same verified archive.

Run `git status --short` and `git diff` in a Git project and review the contents
of each new file. Record the revision, selected files, local adaptations,
conflicts and outstanding checks. Review the changes with your team and
commit through your established process.

Without GitHub, use your existing work record. Without sub-agents, arrange
manual handoffs to separate workers or keep affected steps pending.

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

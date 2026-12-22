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
   templates. Codex projects can also select the
   [GitHub read permissions](#optional-codex-github-read-permissions) and
   separately adopt [scoped Git and GitHub operations](#optional-scoped-git-and-github-operations)
   on a compatible host.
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
- `scripts/` contains the adoption and release tools, the optional scoped Git
  and GitHub helper, contributor checks and
  monitor benchmarks under `scripts/monitor/benchmarks/`.
- `templates/` and `.github/` contain templates and contributor CI.
- `.codex/rules/` contains the project-scoped GitHub read permission rules.
- `adapters/` and `skills/` contain optional integrations.
- `src/workflow_kit/` contains the state, persistence, reporting and monitoring
  packages, including a typing marker.
- `examples/monitor/` contains the monitor pilot walkthrough, script and
  runnable sample inputs.
- `tests/` contains package and contributor tests, including rejection-only
  monitor fixtures under `tests/tooling/fixtures/monitor/`.
- `pyproject.toml` and `uv.lock` define the Python package and contributor
  dependencies.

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

- `gh issue view`, `gh issue list`, `gh issue status`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`, `gh pr status`
- `gh repo view`, `gh repo list`
- `gh run view`, `gh run list`, `gh run watch`
- `gh release list`, `gh release view`
- `gh label list`
- `gh workflow list`, `gh workflow view`
- `gh search issues`, `gh search prs`, `gh search commits`, `gh search code`,
  `gh search repos`

Codex matches these prefixes at the start of the command and permits
additional arguments. They can select any repository accessible to the
user's GitHub credentials, including private repositories, and can use
supported options such as `--log` and `--web`. Searches and repository
lists can span repositories. Run watching polls until completion and can
consume time and API quota. Review these scopes against the installed
[GitHub CLI](https://cli.github.com/manual/) and the user's credentials.
The rules grant no permissions for other command prefixes, including
`gh api`, Git commands and GitHub writes. Existing host restrictions, more
restrictive rules, project trust and the workflow's formal approvals still apply. See
[Codex rules](https://developers.openai.com/codex/rules/) for host compatibility
and matching behavior.

Before adopting or activating the read rules, confirm that the host protects
its execution grant, GitHub CLI executable and executable resolution,
configuration, credentials, and process environment. Some permitted read
commands can start local programs, such as browsers and pagers. The host must
also ensure those programs and their configuration are trusted and protected
from agent modification. See the [GitHub CLI environment documentation](https://cli.github.com/manual/gh_help_environment).
If the host cannot establish these protections, use the ordinary approval
route. Keep these rules out of the active policy, and confirm that the host
requires the ordinary approval for those commands before using them.

1. Have the project maintainer review and approve the rules and their scope.
   Confirm the host requirements before enabling the rules. Workflow Kit
   itself tracks the rules at the active project path, so a trusted checkout
   may load them on restart. For a consumer project, use the verified source
   to preview and apply the explicit selection.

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
   source revision. Recheck the host protections before restarting Codex in
   the already trusted project. Check a routine authorized read. Preserve the
   project's existing trust decision.
   Local computer access with Work Cloud uses managed command rules in
   Agent Security. That host may not load project rules files. Work Cloud
   containers use their existing policies. Some hosts may still prompt.

For updates, compare the previously adopted rules file with the current
project copy and the new verified source. Review and merge the selected
changes using the project's established process. To roll back, remove only
the reviewed added rules file or restore its prior version, preserving
unrelated local changes. Restart Codex and check the resulting policy.

## Optional scoped Git and GitHub operations

The scoped helper is a separate, manual opt-in for hosts that can protect its
installation and authorization. Use normal workflow approvals for supported
operations until the host administrator confirms that the requirements below
hold. The ordinary approval route also remains available for unsupported
operations.

### Host requirements

A Codex command-prefix rule can match an executable and its arguments.
It cannot establish which repository, branch or worktree is active. The
scoped helper validates these identities against an administrator-issued
binding. A project script or editable copy of its binding is unsuitable for
an automatic execution grant.

The host administrator must establish all of the following before enabling
a grant.

- A root-owned installation outside agent-writable directories, including
  root-owned ancestor directories without symlinks or group/other write
  access, holding the verified helper code, its interpreter, dependencies
  and binding. Agents cannot alter or
  replace the executable, imports, binding or the host's grant.
- Protection of the Git repository metadata and common directory, Git and
  GitHub CLI configuration, credentials, hooks, filters and executable
  resolution. The host controls the process environment and all programs
  launched by the helper. Agent-writable executable lookup locations and
  Git/GitHub configuration overrides are incompatible with this grant.
- Stable identity of the authoritative repository and issue worktree,
  including protection against substitution of either path or their
  ancestors. The host serializes Git writers and relevant remote branch,
  authorization and auto-merge changes with helper execution. Independent
  checks of the current branch and pull request are subject to these host
  guarantees.
- The authoritative repository uses GitHub.com. Its default branch is
  `main`, protected on GitHub according to the project's requirements.
  The approved issue exists and names the operation scope. Local
  [worktree](workflow/implementation.md#worktrees-and-branches),
  [approval](workflow/approvals.md) and
  [publication](workflow/publication.md) gates continue to apply.

If the host lacks any of these protections or cannot verify them, use the
ordinary approval route. Read-only project rules can still be adopted
independently when their own host requirements above are met. A trusted
project, an executable with a fixed name, and a local prefix-rule check do
not establish these host guarantees.

### Prepare a scoped installation

1. Obtain the verified source at the approved revision. The administrator
   prepares a dedicated, protected installation for one approved issue and
   repository using the following files at their original relative paths.
   The executable uses the system Python interpreter in isolated mode.
   Confirm the installed system Python version and trusted Git and GitHub
   CLI executables at `/usr/bin/git` and `/usr/bin/gh` on the host.

   - [scripts/scoped_git.py](../scripts/scoped_git.py) (executable)
   - [scripts/scoped_github.py](../scripts/scoped_github.py)
   - [scripts/__init__.py](../scripts/__init__.py)

2. Record the approved issue and the actual canonical absolute paths of the
   authoritative checkout, planned issue worktree and Git common directory.
   Confirm the authoritative remote's fetch and push locations. Prepare
   `binding.json` in the installation root, with the values for this work.
   The following illustrates the schema for a hypothetical issue #12.

   ```json
   {
       "repository": "owner/repo",
       "checkout": "/srv/projects/repo",
       "worktree": "/srv/projects/repo-12",
       "git_common_dir": "/srv/projects/repo/.git",
       "branch": "12-document-cli-help",
       "issue": 12,
       "origin_url": "https://github.com/owner/repo.git",
       "default_branch": "main"
   }
   ```

   Keep this binding under the administrator's control. Record the source
   revision and approved scope in your work record. Confirm the issue
   publication before making a binding. Use a new or re-authorized
   installation for a different issue. Revoke the scoped grant when the
   approved work is completed or cancelled, or when its mandate changes.
   Reopening an issue requires a fresh authorization before the grant is
   enabled again.

3. Check the helper under the ordinary approval route in a disposable
   repository first. Verify the binding, successful reads, expected
   mutations and refusal cases below. Confirm the host protections above
   independently. If the host supports a suitably scoped execution grant,
   have its administrator approve only the exact absolute executable path
   in this protected installation. Keep the host's existing approval
   settings, restrictions and unrelated rules. A reusable grant for
   arbitrary Git commands, GitHub CLI/API calls, a shell or a Python
   interpreter exceeds this scope.

### Use the helper

Invoke the protected executable directly from the bound issue worktree
root. Use the authoritative checkout root only for `worktree-create`
before the bound worktree exists. The helper accepts the following
operations, with each word in capitals denoting a positional argument.
Quote values containing spaces as individual arguments. Use repository
and worktree paths from the authorized binding.

| Operation | Scope |
| --- | --- |
| `worktree-create` | Create the bound branch and dedicated worktree from authoritative `main` when the branch and path are unused. |
| `refs`, `fetch` | Inspect or fetch the scoped refs. |
| `stage PATH...` | Stage explicit regular file paths or tracked file deletions relative to the worktree root. |
| `commit MESSAGE PATH...` | Commit the selected staged files with the supplied message. Selected files must have no unstaged changes. |
| `sync`, `push` | Fast-forward synchronize a clean worktree or push the bound branch. |
| `lease EXPECTED_SHA` | Check the expected current remote commit before a separately approved destructive operation. |
| `repo-read`, `branch-read` | Read the bound GitHub repository or branch. |
| `protection-read`, `rulesets-read` | Read protection for `main` or repository rulesets. |
| `issue-edit TITLE BODY`, `issue-comment BODY` | Update the bound approved issue or its work record. |
| `pr-create TITLE BODY`, `pr-edit TITLE BODY`, `pr-comment BODY`, `pr-ready` | Publish or update the associated PR with its verified head and base. |

For example, from the authorized issue worktree root, an installation at
`/opt/workflow-kit-scoped-12` accepts these operations when their bindings
and preconditions match. Before each mutation, the helper confirms the
bound issue remains open in the approved repository. If the issue cannot
be verified or is closed, the operation is refused.

```sh
/opt/workflow-kit-scoped-12/scripts/scoped_git.py refs
/opt/workflow-kit-scoped-12/scripts/scoped_git.py stage docs/guide.md
/opt/workflow-kit-scoped-12/scripts/scoped_git.py commit "Update guide" docs/guide.md
/opt/workflow-kit-scoped-12/scripts/scoped_git.py push
```

Issue creation continues through the ordinary approved publication route,
because the helper cannot verify and consume a one-time issue-creation
authorization using its fixed binding. History rewrites and branch
deletions use the separate approval route and require the verified expected
remote revision to be checked at the time of the action. The lease check
is a read-only preflight and cannot authorize or execute a rewrite or deletion. Merging, changing repository settings or secrets, releases,
workflow execution, arbitrary Git arguments and unrelated mutations
remain outside the helper's scope.

### Check adoption and roll back

Use the intended host's policy inspection tools to confirm that the
approved executable and routine read prefixes are the only new grants.
Verify that direct Git and GitHub API writes, merges into `main`,
unapproved issue or PR updates and alternate executable paths retain
their normal approval requirements. In a disposable fixture, verify that
the helper refuses the default branch, detached HEAD, another checkout
or repository, a changed branch or destination, invalid paths, unknown
actions, unexpected arguments, a missing, mismatched or closed issue, a
stale lease and unresolved auto-merge state. Verify successful scoped staging
and committing while unrelated changes remain untouched, and synchronization
and pushing only the approved branch. Confirm the live repository's `main`
protection with read-only checks.

Record actual host settings, policy, test outcomes and the source revision.
Compare an authorized routine operation before and after adoption in a
fresh trusted session. If reliable prompt reduction or scope enforcement
cannot be demonstrated, remove the grant and continue through the ordinary
approval route.

To update or roll back, the administrator first removes the scoped grant
and confirms that it is inactive on the host. Restore the previous
binding and code or remove only this installation as appropriate,
preserving other rules and installations. Review any replacement helper
and binding before granting execution again. Existing repository
protection and workflow gates remain in force.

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

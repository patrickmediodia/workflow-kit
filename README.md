# Workflow Kit

Workflow Kit provides reusable [AGENTS.md](AGENTS.md) guidance for planning,
risk-based verification and review, handoff and human approval. It includes
optional worker message and review templates, plus GitHub templates for tracking
that workflow in issues and pull requests.

## Workflow

The orchestrator dispatches each step to a fresh worker, checks handoffs and
obtains human decisions, including any required plan approval.

```mermaid
flowchart LR
    Plan["Plan and<br/>assess risk"] --> Implement["Implement and<br/>self-review"]
    Implement --> Verify["Verify the<br/>change"]
    Verify --> Review["Required<br/>reviews"]
    Review --> Gate["Confirm final<br/>risk and evidence"]
    Gate --> Merge["Human approval<br/>and merge"]
    Merge --> Outcome["Confirm and<br/>record outcome"]
```

- Follow the [risk requirements](AGENTS.md#plan) for verification and review.
  Standard and higher risk changes require independent review. Synthesize
  findings with a separate worker when several reviewers are required.
- After every agreed change to the plan, scope, user stories or acceptance
  criteria, including minor edits, obtain explicit human publication approval
  and confirm the existing remote GitHub issue is updated before proceeding.
  Keep work pending and report missing approval or an unconfirmed update. Without
  GitHub, update the existing work record before proceeding.
- Replan material changes to scope or risk. Recheck failed or stale evidence
  and renew affected checks, reviews and approvals, retaining agreed minimums.
- Keep work pending while requirements or blockers remain unresolved. Obtain
  explicit human approval before publication or irreversible action and for
  the current reviewed revision before merging through the established process.
- For GitHub PRs, follow the [issue-closure checks](AGENTS.md#review-and-handoff)
  before and after merge. Confirm the base and recognized closing issues before
  merge, then verify the intended issues are closed before reporting completion.

## Setup

Check how your coding agent uses [AGENTS.md](AGENTS.md) and delegates work.
No installer, Python toolchain or active Codex configuration is required.

### Download and check the archive

Workflow Kit v0.1.0 is a planned release. Once published, download its [source
ZIP](https://github.com/patrickmediodia/workflow-kit/archive/refs/tags/v0.1.0.zip)
from GitHub.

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
extracted directory contains exactly these files, including the hidden
`.github/` paths.

```text
.github/ISSUE_TEMPLATE/task.md
.github/pull_request_template.md
AGENTS.md
LICENSE
README.md
adapters/codex/README.md
adapters/codex/agents/implementer.toml
adapters/codex/agents/planner.toml
adapters/codex/agents/reviewer.toml
adapters/codex/config.example.toml
skills/verify-acceptance/SKILL.md
skills/verify-acceptance/agents/openai.yaml
templates/dispatch.md
templates/handoff.md
templates/review.md
```

List the files including hidden paths with `find . -type f | sort` from inside
the extracted directory. The source ZIP includes no Git history or engine
files. If the archive has no revision comment, obtain a reference copy of the
source files that the maintainer has verified against the approved commit.
Compare the extracted root with the reference root using `diff -r`. Stop if
that reference is unavailable or the contents differ.

If using the tag ZIP, also download and extract the commit-pinned ZIP in a
separate directory, check it using the same steps, and compare the two
extracted roots with `diff -r`. Compare extracted file contents because
GitHub's compression and archive directory names can change. If a check fails,
a required file is missing or the revision does not match, stop until you have
verified the intended archive. Use only the verified files for adoption.

### Adopt selected files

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
manual handoffs to separate workers or keep affected steps pending.

### Check a release (maintainers)

Before tagging, use a checkout containing the approved `main` commit and set
`revision` to its full SHA. Create an isolated source archive and verify its
contents against that commit. From the repository root in a shell with Git,
`unzip` and standard file tools:

```sh
set -eu
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
git archive --format=zip --prefix=workflow-kit/ \
  --output="$check_dir/candidate.zip" "$revision"
unzip -t "$check_dir/candidate.zip"
unzip -z "$check_dir/candidate.zip"
unzip -q "$check_dir/candidate.zip" -d "$check_dir"
git ls-tree -r --name-only "$revision" | LC_ALL=C sort > "$check_dir/expected"
(cd "$check_dir/workflow-kit" && find . -type f | \
  sed 's|^./||' | LC_ALL=C sort) > "$check_dir/actual"
diff "$check_dir/expected" "$check_dir/actual"
while IFS= read -r path; do
  git show "$revision:$path" | cmp - "$check_dir/workflow-kit/$path"
done < "$check_dir/expected"
```

Compare the archive comment with the approved SHA and the file list with the
required paths above. Exercise setup in a new project and in a project with
existing guidance, license, settings and a conflicting destination. Repeat the
archive check with a missing hidden GitHub template and with a readable ZIP of
a different commit containing the same paths to confirm that adoption stops.
Record the commit SHA, checks and failures in the release work record and
resolve failures before tagging.

After publication, verify the tag resolves to the approved commit and repeat
the download, readability, revision comment and file-list checks with both
GitHub URLs. Compare each extracted root with the candidate using `diff -r`.
Stop if the tag, revision comments, paths or contents differ from the approved
revision. A local candidate check alone cannot establish that the live GitHub
ZIP is correct. Record the live checks against the same SHA before announcing
the release.

## Use

Try the workflow in a fresh agent session with a small, reversible change.
Create an issue or work record using the available templates, then ask the
orchestrator to run the workflow. Inspect the resulting diff and evidence.

A [user story](https://www.atlassian.com/agile/project-management/user-stories) (US)
expresses a role, goal and benefit. [Acceptance criteria](https://www.atlassian.com/work-management/project-management/acceptance-criteria)
(AC) define observable pass or fail outcomes. An [invariant](https://lamport.azurewebsites.net/tla/tutorial/session6.html)
(INV) is a condition true in every reachable state within scope.

Consider a hypothetical issue #12. Name its branch `12-document-cli-help`,
following `<issue-id>-<issue-slug>` with an unpadded numeric issue ID and a
lowercase kebab-case slug. Invalid names include `012-document-cli-help`,
`12-Document-Cli-Help`, `12-document_cli_help` and `codex/12-document-cli-help`.

- US-1 — As a CLI user, I want help to describe the supported output formats so
  I can select a valid format without guessing.
- AC-1 — Help lists text and JSON as supported formats.
- AC-2 — Help lists only formats the CLI accepts.
- INV-1 — In every valid CLI configuration, the default output format is one
  of the supported formats.

**Example dispatch (orchestrator to worker)**

- Role and scope — Verification of AC-2.
- Inputs — Issue #12, diff and revision `abc1234`, CLI help output.
- Constraints — Read-only.
- Completion criteria — Compare listed formats with the formats the CLI accepts.
  Return a handoff with the result and evidence.

**Example handoff (worker to orchestrator)**

- Status — Blocked.
- Evidence — At `abc1234`, the supplied help output lists text and JSON. The
  parser source and a runnable CLI are unavailable. AC-2 is unverified.
- Outstanding — Provide the parser source or runnable CLI at `abc1234` and
  repeat verification of AC-2.

The PR can reference `Refs #12`, map US-1 to AC-1 and AC-2, and record AC-1 as
pass based on current help output and INV-1 as pass based on current
configuration validation checks. A Lightweight change requires self-review and
the review verdict stays pending while AC-2 is unverified.

The PR template defaults to `Closes #...`. For completed issues, repeat the
keyword for each issue when merging into the default branch. For example,
`Closes #12, Closes #34` closes both completed issues. Add `Refs #56` if the PR
also relates to issue #56 or implements only part of it. Use only `Refs #...`
when the PR should close no issues.

AGENTS.md provides guidance to agents. Your project's permissions, checks,
review requirements and approval mechanisms provide enforcement.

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

## License

Workflow Kit is distributed under the [MIT License](LICENSE).

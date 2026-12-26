# Optional integrations

Use files from the same verified revision as your guidance. Preserve existing
host settings, approval requirements and trust decisions. Review each
integration with the project maintainer.

Install [worker roles](../../adapters/README.md) with the manager's
[`--host` option](README.md#choose-your-hosts). Permissions are a separate
[option](README.md#allow-github-reads). Skills are set up by hand, except under
[`--local`](README.md#keep-host-files-out-of-git), where the manager installs
them.

## Optional permissions

Choose approved options on compatible hosts.

- [GitHub read permissions](../../scripts/permissions/github-reads.md) let
  Codex and Claude Code run listed reads without asking. The manager installs
  them with `--github-reads`.
- [Scoped Git and GitHub operations](../../scripts/permissions/README.md)
  describe the separately protected helper.

Follow each option's setup, verification and rollback guidance. The manager
does not edit your permission settings.

## Install and invoke skills

| Host | Copy each skill to | Invoke with |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/<name>/` | `$<name>` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/<name>/` | `/<name>` |

From your project root, copy the whole skill folder from the verified kit
source. This example installs `verify-acceptance` for both hosts. Keep only the
lines for yours.

```sh
mkdir -p .agents/skills .claude/skills
cp -R "/path/to/verified/kit/skills/verify-acceptance" .agents/skills/
cp -R "/path/to/verified/kit/skills/verify-acceptance" .claude/skills/
```

If the project already has that skill, compare the files and merge by hand
instead. Restart the host if the skill does not appear. For other hosts, follow
their skill locations and invocation methods.

Agents start `write-docs-and-issues` themselves, before they write project text.
To stop that in Claude Code, set it to `"user-invocable-only"` in
[`skillOverrides`][skill-overrides]. In Codex, automatic use is untested.

The other skills run only when you invoke them. The model cannot start them on
its own.

- Codex reads `allow_implicit_invocation: false` in `agents/openai.yaml`.
- Claude Code reads `disable-model-invocation: true` in `SKILL.md`. This also
  [stops][skill-control] subagents from preloading the skill and
  session-scoped scheduled tasks from running it.

`disable-model-invocation` is outside the
[Agent Skills specification](https://agentskills.io/specification). Strict
validators and claude.ai uploads [reject it][skill-fields]. Remove the field
only from a copy meant for those uses. That copy no longer blocks automatic
use in Claude Code.

To remove a skill, remove only its reviewed additions and restore prior
settings or files. Preserve local guidance, other skills and recorded
decisions. Custom roles are optional, and the
[workflow rules](../../workflow/README.md) apply independently.

## Optional writing skill

[Install the skill](#install-and-invoke-skills) first. Agents then start
[write-docs-and-issues](../../skills/write-docs-and-issues/) before they draft
or edit documentation, guides, agent instructions, issues, pull requests,
comments on them, worker briefs or handoffs. It has them read
[Writing](../../workflow/artifacts.md#writing) first. It does not cover code,
code comments or chat replies, and grants no approval or permission.

## Optional acceptance-verification skill

[Install the skill](#install-and-invoke-skills) first. Then invoke
[verify-acceptance](../../skills/verify-acceptance/) with the agreed issue or
work record, change and evidence to get story mappings, criterion and
invariant results, and outstanding checks.

## Optional review skills

[Install each skill](#install-and-invoke-skills) first.

- Invoke [review-overview](../../skills/review-overview/) with the agreed work
  record, plan, review scope, change and evidence for a short reviewer
  introduction. Ask for component detail or a walkthrough as needed. Follow
  independent review confidentiality.
- Invoke [review-artifact](../../skills/review-artifact/) with the agreed work
  record, plan, revision, implementation handoff, check results and required
  reviews (including synthesis where required) for a human decision brief.
  Include the prior brief and human decisions when refreshing it.

## Optional drive-to-completion skill

[Install the skill](#install-and-invoke-skills) first. Then invoke
[drive-to-completion](../../skills/drive-to-completion/) with a goal or a parent
issue. It asks for one agreement, then works through the milestone's tickets
until only your decisions are left.

- **Protect the branches first.** Apply the
  [recommended GitHub settings](github-settings.md). Only a separate account for
  the agent lets GitHub itself enforce your approval.
- **Tried in Claude Code only.** The skill has not been run in Codex yet.
- **Host permissions stay yours.** A permission prompt or refusal holds up the
  affected work until you act.
- **Usage limits.** Claude Code v2.1.234 or later
  [can continue by itself](https://code.claude.com/docs/en/interactive-mode) in
  an open interactive session signed in with a claude.ai subscription. In other
  cases, start a session and invoke the skill again with the parent issue.
- **Turns that end early.** `/goal` in
  [Claude Code](https://code.claude.com/docs/en/goal) and
  [Codex](https://learn.chatgpt.com/docs/long-running-work) can keep a session
  working. Include your limits in the goal, and say that it is also met when the
  skill stops. It grants no approval.

## Optional pause and resume skills

[Install both skills](#install-and-invoke-skills) first.

- Invoke [pause-work](../../skills/pause-work/) to stop for now. It stops this
  session's workers and saves the stage, next step, decisions and approvals.
  After initial approval, it also commits and pushes unfinished code to the
  ticket's branch, which makes that code public in a public repository. It asks
  first if the pull request's head is already reviewed or approved.
- Invoke [resume-work](../../skills/resume-work/) in a new session. Name a run,
  issue or pull request if you have several. It checks what was saved against
  the current state, then continues.

Records stay on this computer, in
`${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/`. The host may ask
before it writes there, commits or pushes.

[skill-overrides]: https://code.claude.com/docs/en/skills#override-skill-visibility-from-settings
[skill-control]: https://code.claude.com/docs/en/skills#frontmatter-reference
[skill-fields]: https://code.claude.com/docs/en/skills#using-skill-frontmatter-outside-claude-code

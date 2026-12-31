# Optional integrations

Use this guide to install and start the kit's skills, and to find the
[optional permissions](#optional-permissions). The
[workflow rules](../../workflow/README.md) apply with or without them.

Whatever you add:

- Use files from the same verified revision as your guidance.
- Preserve existing host settings, approval requirements and trust decisions.
- Review each integration with the project maintainer.

[Worker roles](../../adapters/README.md) are installed separately.

## Install and invoke skills

Under [`--local`](README.md#keep-host-files-out-of-git), the manager installs
the skills, so go to step 3. Otherwise, install each skill by hand.

| Host | Copy each skill to | Invoke with |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/<name>/` | `$<name>` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/<name>/` | `/<name>` |

For other hosts, follow their skill locations and invocation methods.

1. If the project already has that skill, compare the files and merge by hand,
   then skip step 2.
2. From your project root, copy the whole skill folder from the verified kit
   source. This example installs `review-overview` for both hosts. Keep only the
   lines for yours.

   ```sh
   mkdir -p .agents/skills .claude/skills
   cp -R "/path/to/verified/kit/skills/review-overview" .agents/skills/
   cp -R "/path/to/verified/kit/skills/review-overview" .claude/skills/
   ```

3. Restart the host if the skill does not appear.
4. Invoke the skill as the table shows.

### Who starts each skill

Agents start `write-docs-and-issues` themselves, before they write project text.
To stop that:

- **Claude Code.** Set it to `"user-invocable-only"` in
  [`skillOverrides`][skill-overrides].
- **Codex.** Set `allow_implicit_invocation: false` in the `agents/openai.yaml`
  of a copy that you installed by hand. Automatic use is untested in Codex. With
  `--local`, do not edit the installed file.

Only you can start the other skills. Claude Code reads
`disable-model-invocation: true` in `SKILL.md`. This also
[stops][skill-control] subagents from preloading the skill and session-scoped
scheduled tasks from running it.

`disable-model-invocation` is outside the
[Agent Skills specification](https://agentskills.io/specification). Strict
validators and claude.ai uploads [reject it][skill-fields]. Remove the field
only from a copy meant for those uses. That copy no longer blocks automatic
use in Claude Code.

### Remove a skill

Remove only its reviewed additions, and restore prior settings or files.
Preserve local guidance, other skills and recorded decisions.

## Optional writing skill

[Install the skill](#install-and-invoke-skills). Agents then read
[Writing](../../workflow/artifacts.md#writing) before they write the text it
covers. The [skill](../../skills/write-docs-and-issues/) grants no approval or
permission.

## Optional review skills

[Install each skill](#install-and-invoke-skills) first.

- **[review-overview](../../skills/review-overview/)** writes a short
  introduction for a reviewer. Invoke it with the agreed work record, plan,
  review scope, change and evidence. Ask for component detail or a walkthrough
  as needed. For an independent review, follow the skill's [confidentiality
  rules](../../skills/review-overview/SKILL.md#for-an-independent-review).
- **[review-artifact](../../skills/review-artifact/)** writes a decision brief
  for a person. Invoke it with the agreed work record, plan, revision,
  implementation handoff, check results and required reviews (including
  synthesis where required). When refreshing a brief, include the prior one and
  human decisions.

## Optional release skill

1. [Install the skill](#install-and-invoke-skills).
2. Invoke [prepare-release](../../skills/prepare-release/) with
   `$prepare-release` in Codex or `/prepare-release` in Claude Code. Identify
   the upstream repository, release channel and your project's release guide.
3. Check the recommendation against the current main SHA. If main moved,
   request a new assessment. For NO-GO, resolve the listed blockers first.

The skill reports its evidence, a proposed version and draft notes. If the
evidence cannot support the version or notes, the skill marks that item
**undetermined** and names the missing evidence. Even a GO leaves every
edit and release step subject to your project's approvals.

## Optional drive-to-completion skill

The [drive-to-completion](../../skills/drive-to-completion/) skill asks for one
agreement, then works through a milestone's tickets until only your decisions
are left. In that agreement, you can also let it approve small ticket plans
itself, up to a number that you set
([what this covers](../../workflow/approvals.md#delegated-approval-of-ticket-plans)).
You can also let it start the next milestone while earlier ones wait for your
merge ([how this works](../../workflow/publication.md#build-on-a-waiting-milestone)).

**Tried in Claude Code and Codex.**

1. [Install the skill](#install-and-invoke-skills).
2. Protect the branches: apply the
   [recommended GitHub settings](github-settings.md). Only a separate account for
   the agent lets GitHub itself enforce your approval.
3. Invoke it with a goal or a parent issue.

While it runs:

- **Host permissions stay yours.** A permission prompt or refusal holds up the
  affected work until you act. For example, by default Claude Code's auto mode
  [blocks merging](https://code.claude.com/docs/en/permission-modes) a pull
  request that no human has approved. That can hold up merges into the
  feature branch, even under a standing approval.
- **Usage limits.** Claude Code v2.1.234 or later
  [can continue by itself](https://code.claude.com/docs/en/interactive-mode) in
  an open interactive session signed in with a claude.ai subscription. In other
  cases, start a session and invoke the skill again with the parent issue.
- **Turns that end early.** `/goal` in
  [Claude Code](https://code.claude.com/docs/en/goal) and
  [Codex](https://learn.chatgpt.com/docs/long-running-work) can keep a session
  working. Include your limits in the goal, and say that the goal is also met
  when the skill stops. A goal grants no approval.

## Optional pause and resume skills

[Install both skills](#install-and-invoke-skills) first.

- **To stop for now,** invoke [pause-work](../../skills/pause-work/). It stops
  this session's workers and saves the stage, next step, decisions and
  approvals. After [initial
  approval](../../workflow/approvals.md#initial-approval), it also updates a
  published issue's body, posts a comment with any results and reasons not yet
  recorded, and commits and pushes unfinished code to the ticket's branch, which
  makes that code public in a public repository. It asks before it commits or
  pushes if the pull request's head is already reviewed or approved.
- **To continue,** invoke [resume-work](../../skills/resume-work/) in a new
  session. Name a run, issue or pull request if you have several. It checks what
  was saved against the current state, then continues.

The saved record stays on this computer, in
`${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/`. The host may ask
before it writes there, commits, pushes or posts.

## Optional progress sharing skill

The [share-progress](../../skills/share-progress/) skill publishes the runs that
you name as a private web page, and updates it while the session works. Read
[what the page shows and what leaves your computer](../monitor/sharing.md)
first.

1. [Install the skill](#install-and-invoke-skills).
2. Invoke it, and name the runs to share.

It needs a host that can publish a private page from the session's temporary
folder. Otherwise, it says so and stops. The publishing that it relies on was
tried in Claude Code, and not in Codex.

## Optional permissions

- [GitHub read permissions](../../scripts/permissions/github-reads.md) let
  Codex and Claude Code run listed reads without asking.
- [Scoped Git and GitHub operations](../../scripts/permissions/README.md) use a
  separately protected helper.

The manager does not edit your permission settings.

[skill-overrides]: https://code.claude.com/docs/en/skills#override-skill-visibility-from-settings
[skill-control]: https://code.claude.com/docs/en/skills#frontmatter-reference
[skill-fields]: https://code.claude.com/docs/en/skills#using-skill-frontmatter-outside-claude-code

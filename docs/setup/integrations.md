# Optional integrations

Use files from the same verified revision as your guidance. Preserve existing
host settings, approval requirements and trust decisions. Review each
integration with the project maintainer.

See the [Codex](../../adapters/codex/README.md) and
[Claude Code](../../adapters/claude/README.md) adapters for worker roles and
[managed components](../setup.md#optional-managed-components) for manager flags.

## Optional permissions

Choose approved options on compatible hosts.

- [GitHub read permissions](../../scripts/permissions/github-reads.md) describe
  the host requirements and standalone installer's `--codex-github-reads`
  selection.
- [Scoped Git and GitHub operations](../../scripts/permissions/README.md)
  describe the separately protected helper.

Follow each option's setup, verification and rollback guidance. The manager
leaves permission configuration under project ownership.

## Install and invoke skills

| Host | Copy each skill to | Invoke with |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills) | `.agents/skills/<name>/` | `$<name>` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/<name>/` | `/<name>` |

Copy the entire skill directory from the verified archive, including bundled
assets and `agents/openai.yaml`, which Codex needs. Merge with existing files
and settings manually. For other hosts, follow their skill locations and
invocation methods.

All three skills run only when you invoke them. The model cannot start them
on its own.

- Codex reads `allow_implicit_invocation: false` in `agents/openai.yaml`.
- Claude Code reads `disable-model-invocation: true` in `SKILL.md`.

`disable-model-invocation` is outside the
[Agent Skills specification](https://agentskills.io/specification). Strict
validators and claude.ai uploads [reject it][skill-fields]. Remove the field
only from a copy meant for those uses. That copy no longer blocks automatic
use in Claude Code.

To remove a skill, remove only its reviewed additions and restore prior
settings or files. Preserve local guidance, other skills and recorded
decisions. Custom roles are optional, and the
[workflow rules](../workflow.md) apply independently.

## Optional acceptance-verification skill

Invoke [verify-acceptance](../../skills/verify-acceptance/) with the agreed
issue or work record, change and evidence to get story mappings, criterion and
invariant results, and outstanding checks.

## Optional review skills

- Invoke [review-overview](../../skills/review-overview/) with the agreed work
  record, plan, review scope, change and evidence for a short reviewer
  introduction. Ask for component detail or a walkthrough as needed. Follow
  independent review confidentiality.
- Invoke [review-artifact](../../skills/review-artifact/) with the agreed work
  record, plan, revision, implementation handoff, check results and required
  reviews (including synthesis where required) for a human decision brief.
  Include the prior brief and human decisions when refreshing it.

[skill-fields]: https://code.claude.com/docs/en/skills#using-skill-frontmatter-outside-claude-code

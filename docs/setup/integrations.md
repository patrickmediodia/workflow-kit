# Optional integrations

Use files from the same verified revision as your guidance. Preserve existing
host settings, approval requirements and trust decisions. Review each
integration with the project maintainer.

See the [Codex adapter](../../adapters/codex/README.md) for worker roles and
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

## Optional acceptance-verification skill

Copy the full [verify-acceptance skill](../../skills/verify-acceptance/) to
`.agents/skills/verify-acceptance/`. Follow the installation and removal
guidance below.

Request `$verify-acceptance` with the agreed issue or work record, change
and evidence to get story mappings, criterion and invariant results, and
outstanding checks.

## Optional review skills

| Source | Codex destination |
| --- | --- |
| [review-overview](../../skills/review-overview/) | `.agents/skills/review-overview/` |
| [review-artifact](../../skills/review-artifact/) | `.agents/skills/review-artifact/` |

- Request `$review-overview` with the agreed work record, plan, review
  scope, change and evidence for a short reviewer introduction. Ask for
  component detail or a walkthrough as needed. Follow independent review
  confidentiality.
- Request `$review-artifact` with the agreed work record, plan, revision,
  implementation handoff, check results and required reviews (including
  synthesis where required) for a human decision brief. Include the prior
  brief and human decisions when refreshing it.

Install skills by copying their entire directories from the verified archive,
including `agents/openai.yaml` for Codex and bundled assets. Merge with
existing files and settings manually. For other hosts, follow their skill
locations and invocation methods. See [Codex skill documentation](https://developers.openai.com/codex/skills).

All three skills require explicit invocation where supported. Custom roles
are optional. To remove a skill, remove only its reviewed additions and
restore prior settings or files. Preserve local guidance, other skills and
recorded decisions. The [workflow rules](../workflow.md) apply independently.

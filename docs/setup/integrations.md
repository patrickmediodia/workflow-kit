# Optional integrations

Use files from the same verified revision as your guidance. Preserve existing
host settings, approval requirements and trust decisions. Review each
integration with the project maintainer.

See the [Codex adapter](../../adapters/codex/README.md) for worker roles and
[managed components](../setup.md#optional-managed-components) for manager flags.

## Optional Codex GitHub read permissions

The [project rules file](../../.codex/rules/workflow-kit-github-reads.rules)
lets compatible trusted Codex projects execute these GitHub CLI prefixes
outside the sandbox without repeated approval.

- `gh issue view`, `gh issue list`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`
- `gh repo view`, `gh run view`, `gh run list`
- `gh release list`, `gh release view`
- `gh label list`, `gh workflow list`

Matching permits additional arguments, including `--repo`, `--log` and
`--web`, and covers any accessible repository, including private ones.
Other prefixes, including `gh api`, Git and GitHub writes, receive no
permissions from this file. Host restrictions, more restrictive rules,
project trust and formal approvals still apply. See [Codex rules](https://developers.openai.com/codex/rules/).

1. Obtain the maintainer's approval of the rules and scope. Trusted Workflow
   Kit checkouts may load their existing rule file on restart. For consumer
   projects, preview and apply from verified source.

   ```sh
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads
   python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads --apply
   ```

   Only the explicit flag adds these rules alongside default files. If local
   customizations block installation, copy only the approved rules file to
   `.codex/rules/workflow-kit-github-reads.rules`. Check all path components
   for symlinks, preserve existing rules, settings and credentials, and
   reconcile differing files manually.

2. Check the installed policy from the project without executing GitHub
   operations.

   ```sh
   codex --version
   codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr view 119
   codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr merge 119
   ```

   Expect an `allow` match for the first policy check and no match from
   this file for the second. Check the remaining reads, representative
   excluded operations and other applicable rules.

3. Review the resulting file with the maintainer, record its source revision
   and restart Codex in the already trusted project. Test an authorized
   read. Work Cloud local computer access uses managed Agent Security rules
   and may ignore project files. Work Cloud containers use existing policies.
   Some hosts may still prompt.

For updates, compare the prior source, current policy and new verified source
before merging. To roll back, restore its saved version or remove only the
reviewed added rule file. Preserve other edits, restart Codex and check policy.

## Optional local monitor

Live reporting and the Linux terminal viewer require uv and Python 3.14.
Use a verified checkout or extracted archive matching the approved guidance
and templates. Keep the tools and state outside the adopting project.
See the [monitor guide](../monitor.md) for installation, reporting, state
configuration and worker dispatch. For incompatible revisions, follow its
[cutover and rollback instructions](../monitor.md#recovery-and-rollback).
Live reporting also works without the viewer.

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

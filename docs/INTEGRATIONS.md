# Optional integrations

Use files from the same verified source revision as the guidance. Review
selected integrations with your project maintainer and preserve existing
host settings, approval requirements and trust decisions. The core
[setup](SETUP.md) works without these integrations.

For worker roles, see the [Codex adapter](../adapters/codex/README.md).
The release manager also supports [optional managed components](SETUP.md#optional-managed-components).

## Optional Codex GitHub read permissions

The kit includes a [project rules file](../.codex/rules/workflow-kit-github-reads.rules)
for Codex hosts that support trusted project rules. Codex can run matching
commands outside the sandbox without requesting permission each time.
The allowed command prefixes are

- `gh issue view`, `gh issue list`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`
- `gh repo view`
- `gh run view`, `gh run list`
- `gh release list`, `gh release view`
- `gh label list`
- `gh workflow list`

Codex matches these prefixes at the start of the command and permits
additional arguments. They can select any repository accessible to the
user's GitHub credentials, including private repositories, and can use
supported options such as `--log` and `--web`. The rules grant no permissions
for other command prefixes, including `gh api`, Git commands and GitHub
writes. Existing host restrictions, more restrictive rules, project trust
and the workflow's formal approvals still apply. See
[Codex rules](https://developers.openai.com/codex/rules/) for host compatibility
and matching behavior.

1. Have the project maintainer review and approve the rules and their scope.
   Workflow Kit itself tracks the rules at the active project path, so a
   trusted checkout may load them on restart. For a consumer project, use the
   verified source to preview and apply the explicit selection.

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
   source revision. Restart Codex in the already trusted project and check a
   routine authorized read. Preserve the project's existing trust decision.
   Local computer access with Work Cloud uses managed command rules in
   Agent Security. That host may not load project rules files. Work Cloud
   containers use their existing policies. Some hosts may still prompt.

For updates, compare the previously adopted rules file with the current
project copy and the new verified source. Review and merge the selected
changes using the project's established process. To roll back, remove only
the reviewed added rules file or restore its prior version, preserving
unrelated local changes. Restart Codex and check the resulting policy.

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

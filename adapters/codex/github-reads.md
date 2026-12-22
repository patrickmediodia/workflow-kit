# Optional GitHub read permissions for Codex

The [project rules file](../../.codex/rules/workflow-kit-github-reads.rules)
allows the following command prefixes to run outside the sandbox on trusted,
compatible Codex hosts. These rules are independent of the role adapter.

- `gh issue view`, `gh issue list`, `gh issue status`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`, `gh pr status`
- `gh repo view`, `gh repo list`
- `gh run view`, `gh run list`, `gh run watch`
- `gh release list`, `gh release view`
- `gh label list`
- `gh workflow list`, `gh workflow view`
- `gh search issues`, `gh search prs`, `gh search commits`, `gh search code`,
  `gh search repos`

Codex matches prefixes with additional arguments, including `--log` and
`--web`. Reads can target any repository accessible to the user's GitHub
credentials, including private repositories. Searches and repository lists
can span repositories. Run watching polls until completion and uses time and
API quota. Git commands, arbitrary API calls and GitHub writes retain ordinary
approval requirements. See the [GitHub CLI manual](https://cli.github.com/manual/)
and [Codex rules](https://developers.openai.com/codex/rules/).

## Host requirements

Before activation, confirm host protection of the execution grant, CLI
executable and resolution, configuration, credentials and process environment.
Read commands can launch browsers and pagers. Those programs and their
configuration must also be trusted and protected from agent modification.
See the [GitHub CLI environment documentation](https://cli.github.com/manual/gh_help_environment).
Existing host restrictions, project trust and formal workflow approvals apply.
If protection is unverified, keep the rules inactive and confirm ordinary
approvals remain required.

Local computer access with Work Cloud uses managed command rules in Agent
Security and may skip project rule files. Work Cloud containers use existing
policies. Some hosts may still prompt.

## Adopt the rules

Have the maintainer approve the rules and scope. Trusted Workflow Kit
checkouts may load the tracked rules on restart. For a consumer project,
use the verified source to preview and apply the optional selection.

```sh
python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads
python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads --apply
```

The flag adds the rule alongside the default files. The default selection,
`--github` and `--templates` leave permissions as they are. If customized
files block selection, manually copy the reviewed rule file to
`.codex/rules/workflow-kit-github-reads.rules`. Check every path component
for symlinks, reconcile differing files by hand and preserve existing rules,
configuration and credentials.

## Check adoption and roll back

From the destination project, inspect the policy without performing the
GitHub operations.

```sh
codex --version
codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr view 119
codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr merge 119
```

The first result should match an `allow` rule and the second should have no
match from this file. Check all listed reads, representative excluded
commands and other applicable rules. Record the maintainer's review and source
revision. Recheck host protections, restart Codex in the already trusted
project and try a routine authorized read. Preserve the project's trust decision.

For updates, compare the previously adopted file, current project copy and new
verified source. Review and merge selected changes through the project process.
To roll back, remove the reviewed addition or restore the prior rule file,
preserving unrelated changes. Restart Codex and recheck the policy.

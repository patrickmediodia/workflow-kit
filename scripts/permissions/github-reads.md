# Optional GitHub read permissions

Compatible agent hosts can allow routine GitHub CLI reads after maintainer
approval. The following command prefixes define the optional read scope.

- `gh issue view`, `gh issue list`, `gh issue status`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`, `gh pr status`
- `gh repo view`, `gh repo list`
- `gh run view`, `gh run list`, `gh run watch`
- `gh release list`, `gh release view`
- `gh label list`
- `gh workflow list`, `gh workflow view`
- `gh search issues`, `gh search prs`, `gh search commits`, `gh search code`,
  `gh search repos`

Review the scope of any additional arguments the host permits, including
`--log` and `--web`. Reads have these effects:

- Reads can target any repository accessible to the user's GitHub credentials,
  including private repositories.
- Searches and repository lists can span repositories.
- Run watching polls until completion and uses time and API quota.

Git commands, arbitrary API calls and GitHub writes retain ordinary approval
requirements. See the [GitHub CLI manual](https://cli.github.com/manual/).

## Host requirements

Before activation:

- Confirm host protection of the execution grant, CLI executable and resolution,
  configuration, credentials and process environment.
- Read commands can launch browsers and pagers. Those programs and their
  configuration must also be trusted and protected from agent modification.
  See the [GitHub CLI environment documentation](https://cli.github.com/manual/gh_help_environment).

Existing host restrictions, project trust and formal workflow approvals apply.
If protection is unverified, keep the rules inactive and confirm ordinary
approvals remain required.

## Adoption, verification and rollback

Have the maintainer review and approve the read scope. Use the host's supported
permission configuration and grant only the reviewed prefixes. Hosts differ:

- Local computer access with Work Cloud uses managed command rules in Agent
  Security and may skip project rule files.
- Work Cloud containers use existing policies.
- Some hosts may still prompt.

Inspect the effective policy against every listed read, representative
excluded commands and other applicable rules. Record the maintainer's review
and source revision. Recheck host protections and try a routine authorized
read in a fresh trusted session. Preserve the project's trust decision.

For updates, compare the previous policy, current configuration and newly
verified source. Review and merge selected changes through the project
process. To roll back, remove the reviewed addition or restore the prior
policy, preserving unrelated changes. Reload the policy and recheck it.

## Codex adoption

The [project rules file](../../.codex/rules/workflow-kit-github-reads.rules)
allows these prefixes with additional arguments outside the sandbox on
trusted, compatible Codex hosts. The rules are independent of the role
adapter. See [Codex rules](https://developers.openai.com/codex/rules/).

Trusted Workflow Kit checkouts may load the tracked rules on restart.
For a consumer project, use the verified source to preview and apply the
optional selection.

```sh
python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads
python3 "/path/to/kit/scripts/init.py" "/path/to/project" --codex-github-reads --apply
```

The flag adds the rule alongside the default files. The default selection,
`--github` and `--templates` leave permissions as they are.

If customized files block selection, preserve existing rules, configuration and
credentials throughout these steps:

1. Check every path component for symlinks. If you find one, stop and ask the
   maintainer.
2. Reconcile differing files by hand.
3. If the project has no file at `.codex/rules/workflow-kit-github-reads.rules`,
   manually copy the reviewed rule file there. Otherwise, keep the reconciled
   file.

## Codex policy checks

From the destination project, inspect the policy without performing the
GitHub operations.

```sh
codex --version
codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr view 119
codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr merge 119
```

The first result should match an `allow` rule and the second should have no
match from this file. Complete the shared adoption checks, including all
listed reads and representative exclusions. After rechecking host protections
and after a rollback, restart Codex in the already trusted project and recheck
the policy.

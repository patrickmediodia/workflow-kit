# Optional GitHub read permissions

One optional setting lets Codex and Claude Code run routine GitHub CLI reads
without asking. It is off until you turn it on. It covers these commands.

- `gh issue view`, `gh issue list`, `gh issue status`
- `gh pr view`, `gh pr list`, `gh pr checks`, `gh pr diff`, `gh pr status`
- `gh repo view`, `gh repo list`
- `gh run view`, `gh run list`, `gh run watch`
- `gh release list`, `gh release view`
- `gh label list`
- `gh workflow list`, `gh workflow view`
- `gh search issues`, `gh search prs`, `gh search commits`, `gh search code`,
  `gh search repos`

Git commands, arbitrary API calls and GitHub writes keep your usual approval
rules.

- [Review the risks](#review-before-turning-it-on).
- [Turn it on](#turn-it-on) in a managed project, or
  [in a Workflow Kit checkout](#in-a-workflow-kit-checkout).
- [Check that it works](#check-that-it-works).
- [Turn it off](#turn-it-off).

## Review before turning it on

Your project's maintainer reviews and approves the read scope first.

- Reads can reach any repository that your GitHub credentials can, including
  private ones. Searches and repository lists can span repositories.
- `gh run watch` and `gh pr checks --watch` poll until the run ends and use
  time and API quota. `gh run view --log` writes to the GitHub CLI cache.
- Protect the `gh` executable and how it is found, its configuration, your
  credentials and the process environment from changes by agents. The same
  applies to the pagers and browsers that `gh` can start. See the
  [environment variables](https://cli.github.com/manual/gh_help_environment).
- **Codex allows any arguments after a listed command, and an allowed command
  runs outside the Codex sandbox.** `--web` starts the program that `GH_BROWSER`
  or `BROWSER` names. `--jq` can print environment variables, including secrets.
  `--repo` and links can name another GitHub server, and `gh` sends
  `GH_ENTERPRISE_TOKEN` or `GITHUB_ENTERPRISE_TOKEN` to it. Do not turn the
  setting on for Codex if the agent's environment holds such a token or other
  secrets. The setting covers every selected host, so you cannot turn it on for
  only one of them. If both are selected and the agent's environment holds such
  a secret, leave it off for both.
- **Claude Code runs a program from your project outside its sandbox.** An edit
  to the hook takes effect on the next `gh` command, and an edited hook can run
  any code, not only approve commands. Review changes to it and to the plugin
  that registers it like any code. `workflow-kit status` reports an edited copy.

If you cannot confirm these protections, leave the setting off.

## Turn it on

Before you start, check that you have:

- a [managed installation](../../docs/setup/README.md#manage-published-releases)
  with a selected host, and without
  [`--local`](../../docs/setup/README.md#keep-host-files-out-of-git), which
  refuses the setting
- a release newer than v0.4.0, as `workflow-kit versions` lists them
- for Claude Code, a system other than Windows, and `python3` 3.9 or later in
  `/opt/homebrew/bin`, `/usr/local/bin`, `/usr/bin` or `/bin`. The hook runs the
  first one, in that order, and ignores a Python anywhere else, such as from
  pyenv, Nix or a virtual environment. Without one there, you get your usual
  prompt.

1. Ask everyone who runs `workflow-kit` in the project to
   [update the command](../../docs/setup/README.md#update-the-command). An older
   command cannot read a project that turns the setting on.
2. If the project has its own file at a path [below](#installed-files), such as
   a hand-copied rules file, move or remove it.
3. Preview. The output names every command that each host gains.

   ```sh
   workflow-kit use --github-reads
   ```

   For a new installation, add `--github-reads` to
   `workflow-kit init --host codex claude`. To move to a newer release at the
   same time, add it to `workflow-kit upgrade`.

4. Repeat with `--apply`, commit every file that it changed, including
   `.workflow-kit/manifest.json` and the [installed files](#installed-files),
   also with [local roles](../../docs/setup/README.md#keep-roles-out-of-git),
   and restart open sessions.

The choice stays through later changes until you turn it off. It covers hosts
you add later, and the preview names what each gains. Removing the last host
turns it off. `workflow-kit status` shows `GitHub reads: yes`.

## Check that it works

Use a session in the trusted project, started at its root.

**Claude Code**

1. From the project root, confirm that the plugin is listed as loaded.

   ```sh
   claude plugin list
   ```

   Look for `workflow-kit-github-reads@skills-dir`.

2. Ask Claude Code to run `gh pr view <number>`. It runs without a prompt.
3. Ask it to run `gh pr view <number> | head`. It asks. Decline.

If the plugin is missing, check that you trusted this folder and started the
session at its root. Managed settings can
[block project plugins](https://code.claude.com/docs/en/plugins/loading) without
an error.

**Codex**

Restart Codex in the trusted project. From the project root, check the policy
without running the GitHub commands.

```sh
codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr view 119
codex execpolicy check --pretty --rules .codex/rules/workflow-kit-github-reads.rules -- gh pr merge 119
```

The first command matches an `allow` rule and the second matches none. Other
rules and managed policy also apply, so then try a listed read in a session.

## Turn it off

For the whole project, preview, repeat with `--apply`, commit and restart open
sessions.

```sh
workflow-kit use --no-github-reads
```

For yourself only:

- **Claude Code.** Add this to `.claude/settings.local.json`, which is for your
  own settings, and restart.

  ```json
  {
    "enabledPlugins": {
      "workflow-kit-github-reads@skills-dir": false
    }
  }
  ```

- **Codex.** The strictest matching rule wins. In your own rules file under
  `~/.codex/rules/`, add a `prefix_rule` with `decision="prompt"` for each
  listed command, and restart.

<a name="change-releases-turn-it-off-or-leave"></a>

## Change releases or leave

To switch the setting off, see [turn it off](#turn-it-off).

- **Upgrade or roll back.** The preview names the commands that become allowed.
  It names those that stop being allowed only for a host that stays selected
  while the setting stays on. Turning the setting off or removing a host lists
  the files removed instead. A rollback restores the previous choice, so it can
  turn the setting on again.
- **A release without the setting.** The command stops without changes. Choose a
  newer release, or add `--no-github-reads`.
- **Edited files.** Changes stop until you restore an edited or deleted file.

### Uninstall or eject

- `workflow-kit uninstall` removes unchanged permission files. It keeps an
  edited one and warns that it may still allow commands.
- `workflow-kit eject` keeps the files, so the permissions stay active. The
  output names the files to delete to turn them off.

### Return to an older command

A command without this setting, such as v0.4.0, can read the project only when
neither the current selection nor the previous one has the setting on. After
turning it off, record one more selection change. For example, add the templates
and remove them again, or the reverse if the project uses them.

```sh
workflow-kit use --templates --apply
workflow-kit use --no-templates --apply
```

Uninstalling and installing again also works.

## How the hosts differ

| | Codex | Claude Code |
| --- | --- | --- |
| Mechanism | A [rules file](https://developers.openai.com/codex/rules/) | A [project plugin](https://code.claude.com/docs/en/plugins/loading) that runs a Python hook |
| Arguments | Any | Only reviewed options |
| Pipes and `&&` chains | Applies when every part is allowed | Asks |
| Redirections and substitutions | Rules do not apply | Asks |
| Sandbox | A command that rules allow runs outside it | The command's sandboxing is unchanged; the hook itself runs outside it |
| Loads in | Trusted projects | Trusted folders, in sessions started at the project or worktree root |

Claude Code allows one plain command that starts with exactly `gh` and a listed
command. Anything else gets your usual prompt, for example:

- outside quotes: chains, pipes, redirections, substitutions, variables,
  wildcards, `~`, backslashes or comments
- inside double quotes: `$`, a backtick, `\` or `!` (single quotes keep every
  character as written)
- more than one line, or a tab or other non-printing character, even inside
  quotes
- another spelling, such as `/usr/bin/gh`, `GH_HOST=x gh` or
  `gh --repo o/r pr view`
- unknown or combined options, including `--web` and `--template`
- a `--repo` other than `owner/repo`, or a link outside `https://github.com/`
- a `--jq` filter that contains `env`
- a request to run outside the Claude Code sandbox

The hook can only allow a command or stay silent. If it is missing, fails,
times out or cannot find Python, you get the usual prompt. Deny and ask rules
[still apply](https://code.claude.com/docs/en/permissions).

## Installed files

| File | Host |
| --- | --- |
| `.workflow-kit/adapters/github-reads.toml` | Any |
| `.codex/rules/workflow-kit-github-reads.rules` | Codex |
| `.claude/hooks/workflow-kit-github-reads.py` | Claude Code |
| `.claude/skills/workflow-kit-github-reads/.claude-plugin/plugin.json` | Claude Code |

The manager does not edit Claude Code settings, `.codex/config.toml` or trust
settings.

The manager accepts only the reads that it knows. A release that lists anything
else needs a newer command.

## In a Workflow Kit checkout

A checkout creates the files for both hosts from your working copy, and Git
ignores them. Run these from the root of each clone and worktree that needs
them. Each previews until you add `--apply`.

| Command | Result |
| --- | --- |
| `uv run workflow-kit roles --github-reads` | Add the permission files |
| `uv run workflow-kit roles` | Refresh the ones that exist, and add none |
| `uv run workflow-kit roles --no-github-reads` | Remove them |

The preview lists every allowed command when it writes a permission file. These
commands replace or remove your edits to the three files, and touch no other
permission files. Restart open sessions after a change. In a managed project,
`roles` rejects both options; use `workflow-kit use` there.

Before you switch to a branch without this setting, or revert the setting, run
`uv run workflow-kit roles --no-github-reads --apply` in that clone or worktree.
Such a branch does not ignore these files, so the Claude Code hook would stay
loaded and `git add -A` could commit it.

## Copies of the rules file

A rules file that you copied into a project by hand, or installed with the
`--codex-github-reads` option of a standalone installer older than v0.5.0, keeps
working and receives no updates. To get updates, move or remove the copy, then
[turn the setting on](#turn-it-on) with the manager. Since v0.5.0, the
standalone installer does not install permissions.

## Other hosts and policies

Grant only the listed prefixes through the host's supported permission
configuration.

- Local computer access with Work Cloud uses managed command rules in Agent
  Security and may skip project rule files.
- Work Cloud containers use existing policies.
- Some hosts may still prompt.

If your organization blocks project plugins, you can add allow rules to your
own Claude Code settings instead, such as `Bash(gh pr view *)`. These rules
allow any option, so the Codex warnings [above](#review-before-turning-it-on)
apply to them too.

For any manual grant, record the maintainer's review and the source revision,
check the effective policy against listed and excluded commands, and try a
routine read in a fresh trusted session. To undo it, remove the addition and
preserve unrelated rules.

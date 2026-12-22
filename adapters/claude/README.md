# Optional Claude Code adapter

These project-scoped subagents supplement the shared
[workflow guidance](../../docs/workflow.md) in Claude Code. The core workflow
works without them. Keep your project's rules, model choices, host controls
and human approval requirements in force.

| Role | Assigned step |
| --- | --- |
| [planner](agents/planner.md) | Research and planning |
| [implementer](agents/implementer.md) | Implementation, fixes and self-review |
| [verifier](agents/verifier.md) | Verification and rechecks |
| [reviewer](agents/reviewer.md) | Independent general review |
| [synthesizer](agents/synthesizer.md) | Review synthesis and dispositions |
| [classifier](agents/classifier.md) | Risk assessment and reassessment |
| [artifact-writer](agents/artifact-writer.md) | Documentation and work record preparation |
| [publisher](agents/publisher.md) | Authorized publication |

## Copy the roles you need

Manual copying is the current installation method.

1. Follow the [setup instructions](../../docs/setup.md) for the core guidance.
   Get the adapter from the same source revision, in a separate directory.
2. Check for name conflicts. Claude Code identifies a subagent only by the
   `name` in its frontmatter, whatever its filename or subfolder. From the
   project root, list the names in project and personal agents, including
   nested folders.

   ```sh
   grep -rsE --include='*.md' '^name:' .claude/agents ~/.claude/agents
   ```

   No output means that no names were found. Also check any `.claude/agents/`
   in directories between your working directory and the repository root, and
   agents supplied by your organization or the `--agents` flag. If a name is
   taken, keep the existing agent or give the new role a unique `name` and use
   it in your dispatch guidance. Do not rely on [precedence][scope] to resolve
   duplicates.
3. Copy the selected role files into the project's `.claude/agents/`. Copy the
   files themselves, because Claude Code does not document support for
   symlinked agent directories.
4. Check that the paths in the copied roles exist in your project. Roles refer
   to `docs/workflow.md` and `docs/workflow/`. If the manager installed your
   guidance under `.workflow-kit/`, adjust the paths as you copy.

   ```sh
   mkdir -p .claude/agents
   sed 's|docs/workflow|.workflow-kit/docs/workflow|g' \
     "/path/to/kit/adapters/claude/agents/planner.md" > .claude/agents/planner.md
   ```

5. Record the source commit SHA, selected files and local changes in your work
   record. [Check adoption](#check-adoption), then review and commit the files
   through your project's process.

## Project instructions

Every role follows `AGENTS.md`. By default, Claude Code
[reads it directly][agents-md] only when there is no `CLAUDE.md`,
`.claude/CLAUDE.md` or `CLAUDE.local.md` in the working directory or above.
Your personal `~/.claude/CLAUDE.md` does not count. This requires Claude Code
2.1.277 or later.

If the project has one of those files, or a session cannot read `AGENTS.md`
directly, add this import to the `CLAUDE.md` beside `AGENTS.md`.

```markdown
@AGENTS.md
```

`CLAUDE.md` belongs to your project, so make this change yourself. Run
`/memory` to confirm that `AGENTS.md` is loaded.

## Dispatch

Follow the [delegation procedure](../../docs/workflow/delegation.md) and
request each role by its `name`. If a role is missing or incompatible, use a
fresh general-purpose worker with the same instructions when project rules
allow it. Otherwise follow the
[worker unavailability route](../../docs/workflow/delegation.md#worker-unavailability).
Role instructions describe responsibilities. The host's own controls govern
access.

## Models and effort

Each role pins a full `model` ID and an `effort` level, so its behavior does
not change when an alias such as `opus` moves to a newer model. Edit your
copies to suit your account.

- **Other models.** Set `model` to another full ID, to an alias or to
  `inherit` for the main conversation's model. Available effort levels
  [depend on the model][effort].
- **Cloud providers.** Amazon Bedrock, Google Cloud and Microsoft Foundry may
  use different IDs. Use your provider's ID, or use an alias and
  [pin its version][provider-pins] for your deployment.

A model chosen for a single dispatch overrides the role's `model`. The
`CLAUDE_CODE_EFFORT_LEVEL` environment variable overrides its `effort`. If
your organization's allowlist blocks a pinned model, Claude Code
[substitutes another][blocked-model]. Follow the
[worker settings procedure](../../docs/workflow/delegation.md#worker-settings)
to record what was used.

## Check adoption

1. Check that the role files parse. This does not check that their values are
   valid.

   ```sh
   claude plugin validate .claude/agents
   ```

2. In a session at the project root, type `@` and confirm that the selected
   roles appear and the others do not. Claude Code normally detects new files
   within seconds. Restart it if they do not appear.
3. Dispatch one small authorized task to a role by name. While it runs, use
   `/tasks` to check its model and effort.

Record the Claude Code version, results and any gaps in the work record.

## Update or remove

To update, compare the recorded source revision with the new one and merge
the changes into your copies, keeping local names, models and paths. Repeat
the checks and record the new revision.

To roll back, restore the previous files. To remove the adapter, delete only
the role files you added and any dispatch guidance that names them. Remove the
`@AGENTS.md` import only if you added it for this adapter and nothing else
needs it.

See the official [subagent documentation][subagents] for your version.

[agents-md]: https://code.claude.com/docs/en/memory#agents-md
[blocked-model]: https://code.claude.com/docs/en/sub-agents#when-an-allowlist-blocks-a-subagent-model
[effort]: https://code.claude.com/docs/en/model-config#adjust-effort-level
[provider-pins]: https://code.claude.com/docs/en/model-config#pin-models-for-third-party-deployments
[scope]: https://code.claude.com/docs/en/sub-agents#choose-the-subagent-scope
[subagents]: https://code.claude.com/docs/en/sub-agents

# Optional scoped Git and GitHub operations

This helper can reduce permission prompts on hosts that support protected,
narrowly scoped execution grants. It validates the current repository, issue,
branch and worktree against a binding that an administrator issues.

1. [Check that your host qualifies](#host-requirements).
2. [Prepare an installation](#prepare-an-installation).
3. [Use the helper](#use-the-helper).
4. [Verify it, and roll it back](#verify-and-roll-back).

## Host requirements

Confirm all of these protections before activation.

- Root-owned verified code, interpreter, dependencies and binding outside
  agent-writable directories, with root-owned ancestors free of symlinks and
  group/other write permissions. Protect executable, imports, binding and
  execution grant from modification or substitution.
- Protected Git metadata and common directory, Git/GitHub CLI configuration,
  credentials, hooks, filters, executable resolution, process environment and
  all child programs. Exclude agent-writable executable lookup locations and
  Git/GitHub configuration overrides.
- Stable authoritative repository and issue worktree paths and ancestors.
  Serialize Git writers and relevant remote branch, authorization and
  auto-merge changes with helper execution.
- An authoritative GitHub.com repository with a protected `main` default
  branch and a published, approved issue that defines the permitted scope.
  Preserve the [worktree](../../workflow/implementation.md#worktrees-and-branches),
  [approval](../../workflow/approvals.md) and
  [publication](../../workflow/publication.md) gates.

The helper supports only tickets based on `main`, so use the ordinary approval
route for a [feature branch](../../workflow/publication.md#feature-branches).

Use the ordinary approval route if any protection is absent or unverified.
A trusted project or command-prefix rule alone is insufficient to establish
repository, branch, or worktree identity. Compatible hosts can separately
opt into [read permissions](github-reads.md) when their requirements are met.

## Prepare an installation

1. Have the administrator obtain the approved source revision and prepare a
   dedicated protected installation for one issue.
2. Copy these three files from `scripts/permissions/` into a `permissions/`
   directory under the installation root, with `scoped_git.py`, the entry point,
   executable.

   - [scoped_git.py](scoped_git.py)
   - [scoped_github.py](scoped_github.py)
   - [__init__.py](__init__.py)

3. The helper uses the system Python interpreter in isolated mode. Confirm
   Python compatibility and trusted Git and GitHub CLI executables at
   `/usr/bin/git` and `/usr/bin/gh`.
4. Confirm issue publication and the authoritative remote's fetch and push
   locations.
5. Prepare `binding.json` at the installation root, using the canonical absolute
   paths and approved scope. This example uses issue #12.

   ```json
   {
       "repository": "owner/repo",
       "checkout": "/srv/projects/repo",
       "worktree": "/srv/projects/repo-12",
       "git_common_dir": "/srv/projects/repo/.git",
       "branch": "12-document-cli-help",
       "issue": 12,
       "origin_url": "https://github.com/owner/repo.git",
       "default_branch": "main"
   }
   ```

   The helper refuses the binding if:

   - the branch is not the issue number followed by hyphenated words of
     lowercase letters and digits, such as `12-document-cli-help`
   - the worktree is the checkout or the Git common directory, is inside either
     or contains either

   For the binding and its grant:

   - Keep the binding under administrator control.
   - Record the source revision and approved scope in the work record.
   - Use a new or reauthorized installation for each issue. Reopening an issue
     requires fresh authorization.
   - Revoke the grant when work ends, is cancelled or its mandate changes.

6. Test in a disposable repository under ordinary approvals, with the
   [checks below](#verify-and-roll-back).
7. Independently confirm the host protections.
8. The administrator can then approve only the protected executable's exact
   absolute path, where supported. Preserve existing restrictions, approval
   settings and unrelated rules. Blanket grants for Git, GitHub CLI/API, shells
   or interpreters exceed this scope.

## Use the helper

Invoke the executable directly from the bound worktree root. For
`worktree-create` only, start from the authoritative checkout before the
worktree exists. For example, with an authorized worktree, matching
preconditions and an installation root of `/opt/workflow-kit-scoped-12`:

```sh
/opt/workflow-kit-scoped-12/permissions/scoped_git.py refs
/opt/workflow-kit-scoped-12/permissions/scoped_git.py stage docs/guide.md
/opt/workflow-kit-scoped-12/permissions/scoped_git.py commit "Update guide" docs/guide.md
/opt/workflow-kit-scoped-12/permissions/scoped_git.py push
```

### Operations

Each capitalized word is a positional argument. Quote values containing spaces
as individual arguments.

| Operation | Scope |
| --- | --- |
| `worktree-create` | Create the bound branch and worktree from authoritative `main` when both are unused. |
| `refs`, `fetch` | Inspect or fetch the scoped refs. |
| `stage PATH...` | Stage explicit regular files or tracked file deletions relative to the worktree root. |
| `commit MESSAGE PATH...` | Commit selected staged files that have no unstaged changes. |
| `sync`, `push` | Fast-forward synchronize a clean worktree or push the bound branch. |
| `lease EXPECTED_SHA` | Read-only expected remote commit check before separately approved destructive operations. |
| `repo-read`, `branch-read` | Read the bound GitHub repository or branch. |
| `protection-read`, `rulesets-read` | Read `main` protection or repository rulesets. |
| `issue-edit TITLE BODY`, `issue-comment BODY` | Update the bound approved issue or its work record. |
| `pr-create TITLE BODY`, `pr-edit TITLE BODY`, `pr-comment BODY`, `pr-ready` | Publish or update the associated PR with its verified head and base. `pr-create` opens a draft. |

### Limits

- Mutations require verification of the bound, open issue in the approved
  repository.
- Issue creation follows ordinary approved publication because its one-time
  authorization cannot be consumed by a fixed binding.
- History rewrites and branch deletions require separate approval and the
  expected remote revision checked at action time. The lease check provides
  neither execution nor authorization.
- Merges, repository settings and secrets, releases, workflow execution,
  arbitrary Git arguments and unrelated mutations remain outside this grant.

## Verify and roll back

To verify:

1. Use the host's policy inspection tools to confirm that the only new grants
   are the approved executable and any separately approved read prefixes.
2. Verify that these retain ordinary approvals: direct Git and GitHub API
   writes, merges into `main`, unapproved issue or PR updates and alternate
   executable paths.
3. In a disposable repository, verify that the helper refuses the default
   branch, detached HEAD, other checkouts or repositories, a changed branch or
   destination, invalid paths, unknown actions or arguments, missing, mismatched
   or closed issues, stale leases and unresolved auto-merge state.
4. Verify that staging and committing preserve unrelated changes, that
   synchronization and pushes affect only the approved branch, and, with
   read-only checks, that live `main` protection remains effective.
5. In a fresh trusted session, compare an authorized routine operation before
   and after adoption.
6. Record host settings, policy, results and source revision.

If reliable prompt reduction or scope enforcement is unverified, remove the
grant and use ordinary approvals.

To update or roll back:

1. Before starting, remove the scoped grant and confirm it is inactive.
2. Restore the prior binding and code, or remove only this installation.
   Preserve other rules and installations.
3. Review replacement code and binding before granting execution again.

Repository protection and workflow gates continue to apply.

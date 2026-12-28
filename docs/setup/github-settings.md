# Recommended GitHub settings

Use this guide to [check](#check) your repository's protection,
[apply](#apply) it, [change or undo](#change-or-undo) it, or get past a
[rule that blocks you](#if-a-rule-blocks-every-merge).

| Where | Setting | Reason |
| --- | --- | --- |
| Default branch | Pull requests only | Nothing lands without a visible diff and CI |
| | Required CI checks | GitHub otherwise allows merging when they fail |
| | No force push, no deletion | Protects shared history |
| Feature branches | [Pull request and CI rules](README.md#review-adoption), plus no force push or deletion | They hold finished tickets that are not on the default branch yet |
| Release tags | No moving or deletion | A published version stays the same |
| Repository | Secret scanning with push protection | Blocks known kinds of credentials before they are published |
| | Vulnerable package alerts | Tells you when a dependency has a known vulnerability |

- Leave every bypass list empty, because agents often work through the owner's
  account.
- Keep stricter settings you already have. Rulesets add to branch protection,
  and the strictest rule applies.
- Agents may run the [check commands](#check) and report gaps. An agent changes
  or disables a setting only after the owner approves that exact change.

## What these settings cannot do

GitHub cannot tell the difference between you and an agent that uses your
account. The settings stop mistakes, but an agent with your admin rights can
still merge or change them.

To make GitHub enforce "ask me before merging", give the agent its own account
or app with write access but not admin, and require your approving review.

**Do not require an approving review while you share an account.** You cannot
approve a pull request that your account opened, so nothing could merge. If the
owner asks for that rule anyway, stop and explain why: the choice is theirs, but
the agent needs its own account first, or nothing can merge.

## Availability

| Setting | Public | Private, paid plan | Private, free plan |
| --- | --- | --- | --- |
| Branch and tag rules | Yes | Yes | No |
| Secret scanning and push protection | Yes | Organizations with GitHub Secret Protection. Personal repositories only with Enterprise Managed Users | No |
| Vulnerable package alerts | Yes | Yes | Yes |

Without branch rules, the
[merge checks](../../workflow/publication.md#merge-and-closure) are your only
protection, so do not leave merges unattended. Without secret scanning, consider
running a secret scanner in CI.

## Check

These commands only read. Run them from the project with the
[GitHub CLI](https://cli.github.com/), signed in as an administrator. If your
default branch is not `main`, replace `main`.

```sh
# Rulesets on the default branch and on feature branches
gh api 'repos/{owner}/{repo}/rules/branches/main' --jq '.[] | {type, parameters, ruleset_id}'
gh api 'repos/{owner}/{repo}/rules/branches/feature/1-example' --jq '.[] | {type, parameters, ruleset_id}'

# Who can bypass a ruleset: use each ruleset_id from above
gh api 'repos/{owner}/{repo}/rulesets/<ruleset_id>' --jq '.bypass_actors'

# Tag rulesets: list them, then show what each one covers and who can bypass it
gh api 'repos/{owner}/{repo}/rulesets' --jq '.[] | select(.target == "tag") | [.id, .name, .enforcement] | @tsv'
gh api 'repos/{owner}/{repo}/rulesets/<ruleset_id>' --jq '{conditions, rules: [.rules[].type], bypass_actors}'

# Branch protection: repeat with an existing feature branch in place of main
gh api 'repos/{owner}/{repo}/branches/main/protection' --jq '{
  pull_request_required: (.required_pull_request_reviews != null),
  required_approvals: .required_pull_request_reviews.required_approving_review_count,
  bypass_allowances: .required_pull_request_reviews.bypass_pull_request_allowances,
  required_checks: [.required_status_checks.checks[]?.context],
  enforce_admins: .enforce_admins.enabled,
  force_push_allowed: .allow_force_pushes.enabled,
  deletion_allowed: .allow_deletions.enabled
}'

# Secret scanning and push protection
gh api 'repos/{owner}/{repo}' --jq '.security_and_analysis | {secret_scanning, secret_scanning_push_protection}'

# Vulnerable package alerts
gh api 'repos/{owner}/{repo}/vulnerability-alerts' --silent && echo "Alerts are on"
```

- A branch is covered if its rulesets and branch protection together include
  every setting. No output from a ruleset command means no ruleset applies.
- Release tags are covered if an `active` tag ruleset includes them, has the
  `update` and `deletion` rules and has an empty `bypass_actors` list.
- In branch protection, `enforce_admins` must be `true`. Otherwise
  administrators bypass it.
- `bypass_allowances` must be `null` or list nobody. Anyone listed can skip the
  pull request rule.
- "Branch not protected" and "Vulnerability alerts are disabled" mean the setting
  is off. "Not Found" usually means you lack admin access. "Upgrade to GitHub
  Pro" means your plan does not include the setting.

## Apply

First run the [check commands](#check) and keep the output. Steps 2 and 3 also
refuse direct pushes from release jobs and bots, so move those to pull requests.

1. List the checks on a recent pull request. Choose only jobs that run on every
   pull request, and copy their names exactly, because GitHub waits forever for a
   check that never reports. The command lists check runs, not commit statuses.

   ```sh
   gh api --paginate 'repos/{owner}/{repo}/commits/refs/pull/<number>/head/check-runs' --jq '.check_runs[] | [.name, .app.id] | @tsv'
   ```

2. Protect the default branch. Add one entry for each check, with its name and
   app ID.

   ```sh
   gh api --method POST 'repos/{owner}/{repo}/rulesets' --input - <<'JSON'
   {
     "name": "Protect default branch",
     "target": "branch",
     "enforcement": "active",
     "bypass_actors": [],
     "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
     "rules": [
       {"type": "deletion"},
       {"type": "non_fast_forward"},
       {"type": "pull_request", "parameters": {
         "required_approving_review_count": 0,
         "dismiss_stale_reviews_on_push": false,
         "require_code_owner_review": false,
         "require_last_push_approval": false,
         "required_review_thread_resolution": false
       }},
       {"type": "required_status_checks", "parameters": {
         "strict_required_status_checks_policy": false,
         "do_not_enforce_on_create": false,
         "required_status_checks": [
           {"context": "<check name>", "integration_id": <app ID>}
         ]
       }}
     ]
   }
   JSON
   ```

3. If you use [feature branches](README.md#review-adoption), repeat step 2 with
   these values:

   - `name`: `Protect feature branches`
   - `include`: `refs/heads/feature/*`
   - `do_not_enforce_on_create`: `true`

4. Protect release tags from being moved or deleted. New tags still work.
   Change `v*` to match your tag names. List any tag that you move on purpose,
   such as `refs/tags/v1`, in `exclude`.

   ```sh
   gh api --method POST 'repos/{owner}/{repo}/rulesets' --input - <<'JSON'
   {
     "name": "Protect release tags",
     "target": "tag",
     "enforcement": "active",
     "bypass_actors": [],
     "conditions": {"ref_name": {"include": ["refs/tags/v*"], "exclude": []}},
     "rules": [
       {"type": "update"},
       {"type": "deletion"},
       {"type": "non_fast_forward"}
     ]
   }
   JSON
   ```

5. Turn on vulnerable package alerts.

   ```sh
   gh api --method PUT 'repos/{owner}/{repo}/vulnerability-alerts'
   ```

6. If your [plan includes](#availability) secret scanning, turn it on with push
   protection.

   ```sh
   gh api --method PATCH 'repos/{owner}/{repo}' --silent --input - <<'JSON'
   {"security_and_analysis": {
     "secret_scanning": {"status": "enabled"},
     "secret_scanning_push_protection": {"status": "enabled"}
   }}
   JSON
   ```

7. Run the [check commands](#check) again.

### Change or undo

Steps 2 to 4 fail with "Name must be unique" if a ruleset has that name. To
change that ruleset:

1. Find its ID and save its current rules, replacing any older copy. After you
   send a change, do not run these commands again until you have finished, or
   you overwrite the copy that you need to undo it.

   ```sh
   gh api 'repos/{owner}/{repo}/rulesets' --jq '.[] | [.id, .name] | @tsv'
   gh api 'repos/{owner}/{repo}/rulesets/<ruleset_id>' --jq '{name, target, enforcement, bypass_actors, conditions, rules}' > ~/ruleset-<ruleset_id>-before.json
   ```

2. Copy the file to `~/ruleset-new.json` and edit the copy. **Keep every rule
   you want: the new `rules` list replaces the old one.**
3. Send it.

   ```sh
   gh api --method PUT 'repos/{owner}/{repo}/rulesets/<ruleset_id>' --silent --input ~/ruleset-new.json
   ```

To undo, reverse only what you changed. Your kept output shows what was off.

- Changed ruleset: send `~/ruleset-<ruleset_id>-before.json` with the same
  command.
- New ruleset:
  `gh api --method DELETE 'repos/{owner}/{repo}/rulesets/<ruleset_id>'`
- Alerts, if they were off:
  `gh api --method DELETE 'repos/{owner}/{repo}/vulnerability-alerts'`
- Push protection, then secret scanning, each only if it was off. `<setting>` is
  `secret_scanning_push_protection` or `secret_scanning`:

  ```sh
  gh api --method PATCH 'repos/{owner}/{repo}' --silent -f 'security_and_analysis[<setting>][status]=disabled'
  ```

## If a rule blocks every merge

Usually a required job was renamed or removed, or a path or branch filter skipped
its workflow.

1. If you can, fix the cause in the blocked pull request, for example by
   restoring the job's name.
2. If a required check itself is wrong, the owner corrects or removes that
   check, and the rest of the protection stays on. Do this in every ruleset and
   branch protection rule where some pull requests into a covered branch do not
   report it.
3. If merges are still blocked, the owner opens **Settings > Rules > Rulesets**,
   sets the ruleset to **Disabled**, merges and sets it back to **Active**. For
   branch protection, the owner edits the rule and restores it afterwards.
4. Run the [check commands](#check), and record what was changed and why.

## Delete a finished feature branch

**Warning:** disabling the feature branch ruleset unprotects every `feature/*`
branch until it is **Active** again.

The owner sets the ruleset to **Disabled** under **Settings > Rules >
Rulesets**, deletes the branch and sets it back to **Active**. For branch
protection, the owner edits the rule and restores it afterwards. Then run the
[check commands](#check), and record what was changed and why.

## Fix a bad release tag

**Warning:** disabling the tag ruleset unprotects every release tag until it is
**Active** again.

If you can, publish a new version instead. Otherwise, the owner sets the tag
ruleset to **Disabled** under **Settings > Rules > Rulesets**, moves or deletes
the tag and sets it back to **Active**. Run the [check commands](#check), and
record what was changed and why. Then correct its release and check the
downloads again.

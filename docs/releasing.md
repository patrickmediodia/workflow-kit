# Release Workflow Kit

Take a release from a version change to an announcement. Consumer projects use
their own checks and release processes.

1. [Set the version](#set-the-version) and open a pull request.
2. [Write the release notes](#release-notes-for-the-manager).
3. [Approve and merge](#approve-and-merge). **Needs human approval.**
4. [Check the candidate](#check-the-candidate).
5. [Tag the release](#tag-the-release). **Needs human approval.**
6. [Check the published downloads](#check-the-published-downloads).
7. [Publish the release](#publish-the-release). **Needs human approval.**
8. [Check the release, then announce it](#check-before-announcing).

## Request a release assessment

Before you set the version, you can use
[prepare-release](setup/integrations.md#optional-release-skill) to identify
changes and propose a version and notes. Mark any candidate checks that
must wait for the approved merge as pending. They block GO.

If you use the skill, after the merge, [check the candidate](#check-the-candidate) and request a
fresh assessment of the approved commit before tagging. Keep the approved
notes unchanged except for the SHA. If the assessment calls for other edits,
return to review and approval. A recommendation never authorizes a step.

## Set the version

1. In `pyproject.toml`, set `version` to the release's `MAJOR.MINOR.PATCH`,
   without the `v`.
2. Run `uv lock`.
3. Open a pull request with `pyproject.toml` and `uv.lock`.
4. [Rate](../workflow/risk.md#lightweight-limits) the release edit, which is the
   version change and anything else edited for the release, on its diff. The
   risk of publishing needs no more reviewers: the checks below cover it.

## Release notes for the manager

Write the notes before you ask for approval to merge, tag or publish:

- Include exactly one line with the approved 40-character lowercase commit SHA.

  ```text
  Approved-Commit: <approved full commit SHA>
  ```

  Before the merge, leave that SHA as a clearly marked blank, as above. After
  the merge, fill in the merge commit and change nothing else.
- If a release needs a newer command, say so first in the notes, and link to the
  migration steps.
  - A new command option needs a newer command. So can something that older
    commands do not know, such as an added, renamed or removed guide under
    `workflow/`, a new skill setting or a new GitHub read.
  - Link to [update the command](setup/README.md#update-the-command) and to any
    other steps that move a project to this release. If no guide has those
    steps, write them in the notes.
- If the release changes a skill, tell people who copied it to update it
  together with the guides.
- If the release changes the
  [GitHub read list](../adapters/github-reads.toml) or the
  [Claude Code hook](../adapters/claude/github_reads.py), say what becomes
  allowed or stops being allowed.

## Approve and merge

1. Get explicit human [approval](../workflow/approvals.md#final-approval) to
   merge. In each request to approve a release step, show the final notes, and
   list breaking changes and any merged change that lacked its required review.
   To cover merge, tag and publish in one request, follow
   [several steps at once](../workflow/approvals.md#approve-several-steps-at-once):
   name each step in order, its target, the checks that must pass before it and
   the text to publish. At Critical, each irreversible action, such as pushing
   the tag, still needs its own approval.
2. [Merge](../workflow/publication.md#merge-and-closure) the pull request into
   `main`.

The merge commit of the release pull request on `main` is the **approved
commit**. The steps below use its full SHA.

## Check the candidate

The candidate is the ZIP that you build from the commit to release. You need
Git, Bash and Python 3.14.x.

1. Run `bash`. Step 4 closes this shell at its first failure, and your terminal
   stays open.
2. At the root of a clean checkout of the approved commit, confirm that
   `python3 --version` reports Python 3.14.x.
3. Run the [development checks](contributing.md#development-checks).
4. Test and package the commit, with its full SHA.

   ```sh
   set -eu
   revision='<approved full commit SHA>'
   check_dir=$(mktemp -d)
   python3 -m unittest discover -s tests/release
   python3 scripts/release/package.py "$revision" "$check_dir/candidate.zip"
   ```

   Success prints the SHA and the path of the ZIP. See
   [what packaging checks](#what-packaging-checks), or
   [build the candidate by hand](#build-the-candidate-by-hand).
5. [Rehearse the candidate](#rehearse-the-candidate).
6. Record the SHA and the results. Resolve failures before tagging.

### Rehearse the candidate

Use disposable projects only.

1. Confirm that the
   [expected source file list](setup/standalone.md#expected-source-files)
   matches the files in the approved commit.
2. Check that ZIPs with missing hidden files or incorrect commit bytes are
   rejected.
3. Exercise [standalone setup](setup/standalone.md#adopt-selected-files) in new
   and existing projects that have local guidance, licenses, settings and
   conflicting paths. Check:
   - the [default files](setup/standalone.md#default-files), guide links and
     opt-in templates
   - [upgrade and rollback](setup/standalone.md#upgrade-or-roll-back), retained
     rules and restored paths
4. Install the [manager](setup/README.md#install-the-command) from the verified
   candidate so that it does not replace your own command, for example with
   `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` set to temporary folders. Run the command
   from that bin folder. Check `workflow-kit --version` and
   `workflow-kit --help`, and run the
   [locked tooling tests](contributing.md#development-checks).
5. Rehearse install, version and host changes, rollback, migration, uninstall and
   eject. **Pass `--project` to each rehearsal command that accepts it, so that
   none acts on the kit checkout.**
   - Repeat for Codex, Claude Code and both.
   - Repeat with and without `--local-roles` and `--github-reads`.
   - Repeat with `--local`, which includes `--local-roles` and cannot be used
     with `--github-reads`.

The installed command fetches releases only from GitHub. To rehearse the
unpublished candidate, start the command from a script that replaces the release
list and the release download with local ones. The
[lifecycle tests](../tests/tooling/test_manager_lifecycle.py) show what to
replace.

## Tag the release

1. Confirm that the merge added only the approved diff, and that hosted checks
   passed on the merged commit.
2. Confirm that the commit to tag contains the intended
   [release workflow](../.github/workflows/release.yml), and that its
   `pyproject.toml` version matches the tag. No check compares them.
3. Get explicit human approval to tag, unless the human already approved a
   request that named this step, its checks passed and nothing requires you to
   [stop and ask again](../workflow/approvals.md#approve-several-steps-at-once).
4. Push a `vMAJOR.MINOR.PATCH` tag that resolves to the approved SHA.

With the [recommended settings](setup/github-settings.md), a pushed release tag
cannot be moved or deleted. For a wrong one, see
[fix a bad release tag](setup/github-settings.md#fix-a-bad-release-tag).

## Check the published downloads

1. Require a successful hosted run of the
   [release workflow](../.github/workflows/release.yml). It starts when you push
   the tag. It has read-only repository access and checks ZIPs as data. It does
   not create tags, upload assets or publish.
2. From a checkout of the approved commit, with Python 3.14.x, Git and network
   access, confirm that the tag resolves to the approved SHA.
3. Run the live comparison, with your tag and SHA.

   ```sh
   revision='<approved full commit SHA>'
   python3 scripts/release/verify_release.py patrickmediodia/workflow-kit '<tag>' "$revision"
   ```

   [`verify_release.py`](../scripts/release/verify_release.py) checks both the
   tag and full-SHA ZIPs against Git. It accepts a different top folder name or
   ZIP encoding. You can also
   [compare them by hand](#compare-the-downloads-by-hand).
4. Record the hosted run and the comparison results against the approved SHA.
   Resolve failures before you publish or announce the release.

## Publish the release

1. Confirm that the hosted release workflow and the download checks passed.
2. Get explicit human approval to publish, unless the human already approved a
   request that named this step, its checks passed and nothing requires you to
   [stop and ask again](../workflow/approvals.md#approve-several-steps-at-once).
3. Publish a stable release on the `vMAJOR.MINOR.PATCH` tag that you pushed and
   checked, with the [notes](#release-notes-for-the-manager).

## Check before announcing

Use a `workflow-kit` command installed from the verified release, and a
disposable project.

1. Confirm that the release appears in `workflow-kit versions`.
2. Preview an installation, check the selected SHA, hosts and files, then apply.

   ```sh
   workflow-kit init --project "/path/to/disposable/project" --host codex claude
   workflow-kit init --project "/path/to/disposable/project" --host codex claude --apply
   ```

3. Check `status`, then the project's `AGENTS.md` and the workflow links.

   ```sh
   workflow-kit status --project "/path/to/disposable/project"
   ```

4. Uninstall: preview, then apply. To eject instead, use `eject` in both
   commands.

   ```sh
   workflow-kit uninstall --project "/path/to/disposable/project"
   workflow-kit uninstall --project "/path/to/disposable/project" --apply
   ```

5. Record the results, then announce the release.

## What the checks cover

### What packaging checks

[`package.py`](../scripts/release/package.py) verifies an archive of the exact
commit, including hidden files. Dirty and untracked files do not affect it.

- The output's parent folder must exist and support hard links. An existing file
  or dangling link at the output path blocks creation.
- To retry, keep the output folder stable and choose a new output path.

### Build the candidate by hand

With Git and ZIP tools, create the candidate in a new temporary directory.

```sh
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
git archive --format=zip --prefix=workflow-kit/ \
  --output="$check_dir/candidate.zip" "$revision"
```

1. Before extraction, follow the
   [archive checks](setup/standalone.md#download-and-check-the-archive), and
   require the SHA comment.
2. Compare the ZIP's relative file list with
   `git ls-tree -r --name-only "$revision"`, and each file with
   `git show "$revision:<path>"`.
3. Compare adopted files and the published downloads with this verified
   candidate.

Delete unwanted candidates yourself.

### Compare the downloads by hand

1. Repeat the
   [manual archive checks](setup/standalone.md#download-and-check-the-archive)
   for both URLs, the tag ZIP and the full-SHA ZIP.
2. Compare each extracted root with the verified candidate, using `diff -r`.

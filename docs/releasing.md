# Release Workflow Kit

Take a release from a version change to an announcement. Consumer projects use
their own checks and release processes.

1. [Set the version](#set-the-version). **Needs human approval.**
2. [Check the candidate](#check-the-candidate).
3. [Write the release notes](#release-notes-for-the-manager).
4. [Tag the release](#tag-the-release). **Needs human approval.**
5. [Check the published downloads](#check-the-published-downloads).
6. [Publish the release](#publish-the-release). **Needs human approval.**
7. [Check the release, then announce it](#check-before-announcing).

One request can cover merge, tag and publish, under
[several steps at once](../workflow/approvals.md#approve-several-steps-at-once).
In the approval request, show the final notes, and list breaking changes and any
merged change that lacked its required review.

[Rate](../workflow/risk.md#lightweight-limits) the release edit, which is the
[version change](#set-the-version) and anything else edited for the release, on
its diff. The checks below cover the risk of publishing, so it needs no more
reviewers.

## Set the version

1. In `pyproject.toml`, set `version` to the release's `MAJOR.MINOR.PATCH`,
   without the `v`. `workflow-kit --version` reports it.
2. Run `uv lock`, which records the version in `uv.lock`.
3. Open a pull request with both files.
4. Get explicit human approval to merge, then merge it into `main`.

## Check the candidate

You need Git, Bash and Python 3.14.x.

1. Run the [development checks](contributing.md#development-checks).
2. Start a new shell at the root of a clean checkout of the approved `main`
   commit, and confirm that `python3 --version` reports Python 3.14.x.
3. Test and package the commit, with its approved full SHA. `set -eu` closes the
   shell at the first failure.

   ```sh
   set -eu
   revision='<approved full commit SHA>'
   check_dir=$(mktemp -d)
   python3 -m unittest discover -s tests/release
   python3 scripts/release/package.py "$revision" "$check_dir/candidate.zip"
   ```

   Success prints the SHA and the path of the ZIP, your candidate. See
   [what packaging checks](#what-packaging-checks), or
   [build the candidate by hand](#build-the-candidate-by-hand).
4. [Rehearse the candidate](#rehearse-the-candidate).
5. Record the SHA and the results. Resolve failures before tagging.

### Rehearse the candidate

Use disposable projects only.

1. Confirm that the [file list](setup/standalone.md#expected-source-files)
   matches the approved commit.
2. Check that ZIPs with missing hidden files or incorrect commit bytes are
   rejected.
3. Exercise [standalone setup](setup/standalone.md#adopt-selected-files) in new
   and existing projects that have local guidance, licenses, settings and
   conflicting paths. Check:
   - the [default files](setup/standalone.md#default-files), guide links and
     opt-in templates
   - [upgrade and rollback](setup/standalone.md#upgrade-or-roll-back), retained
     rules and restored paths
4. Install the [manager](setup/README.md#install-the-command) as an isolated uv
   tool from the verified candidate. Check `workflow-kit --version` and
   `workflow-kit --help`, and run the
   [locked tooling tests](contributing.md#development-checks).
5. Rehearse install, version and host changes, rollback, migration, uninstall and
   eject. **Pass `--project` to each rehearsal command that accepts it, so that
   none acts on the kit checkout.**
   - Repeat for Codex, Claude Code and both.
   - Repeat with and without `--local-roles` and `--github-reads`.
   - Repeat with `--local`, which includes `--local-roles` and cannot be used
     with `--github-reads`.

Use local fixture releases for the unpublished candidate. The installed command
fetches releases only from GitHub. The
[lifecycle tests](../tests/tooling/test_manager_lifecycle.py) show how to
substitute a fixture.

## Release notes for the manager

Write the notes before you ask to tag or publish:

- Include exactly one line with the approved 40-character lowercase commit SHA.

  ```text
  Approved-Commit: <approved full commit SHA>
  ```

- If a release needs a newer command, say so first in the notes, and link to the
  migration steps.
- If the release changes a skill, tell people who copied it to update it together
  with the guides.
- If the release changes the
  [GitHub read list](../adapters/github-reads.toml) or the
  [Claude Code hook](../adapters/claude/github_reads.py), say what becomes
  allowed or stops being allowed.

## Tag the release

1. Confirm that the merge added only the approved diff, and that hosted checks
   passed on the merged commit.
2. Confirm that the commit to tag contains the intended
   [release workflow](../.github/workflows/release.yml), and that its
   `pyproject.toml` version matches the tag. No check compares them.
3. Get explicit human approval to tag.
4. Push a `vMAJOR.MINOR.PATCH` tag that resolves to the approved SHA.

With the [recommended settings](setup/github-settings.md), a pushed release tag
cannot be moved or deleted. For a wrong one, see
[fix a bad release tag](setup/github-settings.md#fix-a-bad-release-tag).

## Check the published downloads

1. Require a successful hosted run of the
   [release workflow](../.github/workflows/release.yml). It starts when you push
   the tag. See [what it checks](#what-the-release-workflow-checks).
2. From the reviewed checkout, with Python 3.14.x, Git and network access,
   confirm that the tag resolves to the approved SHA.
3. Run the live comparison, with your tag and SHA.

   ```sh
   revision='<approved full commit SHA>'
   python3 scripts/release/verify_release.py patrickmediodia/workflow-kit '<tag>' "$revision"
   ```

   [`verify_release.py`](../scripts/release/verify_release.py) checks both the
   tag and full-SHA ZIPs against Git, allowing variations in root names and
   encoding. It reports each result and exits nonzero on any failure. You can
   also [compare them by hand](#compare-the-downloads-by-hand).
4. Record the hosted run and the comparison results against the approved SHA.
   Resolve failures before you publish or announce the release.

## Publish the release

1. Confirm that the hosted release workflow and the download checks passed.
2. Get explicit human approval to publish.
3. Publish a stable `vMAJOR.MINOR.PATCH` release with the
   [notes](#release-notes-for-the-manager).

## Check before announcing

Use a verified manager and a disposable project.

1. Confirm that the release appears in `workflow-kit versions`.
2. Preview an installation, check the selected SHA, hosts and files, then apply.

   ```sh
   workflow-kit init --project "/path/to/disposable/project" --host codex claude
   workflow-kit init --project "/path/to/disposable/project" --host codex claude --apply
   ```

3. Check `status`, then the root entry and the workflow links.

   ```sh
   workflow-kit status --project "/path/to/disposable/project"
   ```

4. Uninstall or eject, previewing first and then repeating with `--apply`.
5. Record the results, then announce the release.

The [setup guide](setup/README.md#manage-published-releases) explains the
manager's commands.

## What the checks cover

### What packaging checks

[`package.py`](../scripts/release/package.py) verifies an archive of the exact
commit, including hidden files. Dirty and untracked files do not affect it.

- It checks regular file paths, bytes, readability and the required SHA comment
  against Git.
- The output's parent folder must exist and support hard links. An existing file
  or dangling link at the output path blocks creation.
- A failure exits nonzero and cleans up temporary files.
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
3. Use this verified candidate as the reference for adoption and for the
   published downloads.

Delete unwanted candidates yourself.

### What the release workflow checks

The [release workflow](../.github/workflows/release.yml) runs on `v*` tag pushes
and skips deletions. It:

1. requires `vMAJOR.MINOR.PATCH`, with decimal numbers
2. checks a lightweight or annotated tag against the push event and the fetched
   `origin/main`
3. selects Python 3.14 and runs the release unittest suite
4. verifies the candidate and both GitHub ZIPs

It has read-only repository access and checks ZIPs as data. It does not create
tags, upload assets or publish.

### Compare the downloads by hand

1. Repeat the
   [manual archive checks](setup/standalone.md#download-and-check-the-archive)
   for both URLs, the tag ZIP and the full-SHA ZIP.
2. Compare each extracted root with the verified candidate, using `diff -r`.

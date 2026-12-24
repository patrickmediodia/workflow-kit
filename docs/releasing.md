# Release Workflow Kit

This guide is for Workflow Kit contributors and maintainers. Consumer projects
use their own checks and release processes.

Tagging and publishing each need explicit human approval. One request can cover
merge, tag and publish under
[several steps at once](workflow/approvals.md#approve-several-steps-at-once).
Show the final notes, and list breaking changes and any merged change that
lacked its required review.

[Rate the edit](workflow/risk.md#lightweight-limits) on its diff. Publishing risk
is covered by the checks below, not by more reviewers.

For each release:

1. Before tagging, confirm that the merge added only the approved diff and that
   hosted checks passed on the merged commit.
2. Publish only after the hosted release workflow and download checks pass.

## Check the candidate

Run the [development checks](contributing.md#development-checks) first.

Use Git and Bash for the candidate checks, which include tests of the
workflow's provenance gates. From the root of a clean checkout of the approved
`main` commit, confirm `python3 --version` reports Python 3.14.x, then substitute
the approved full SHA.

```sh
set -eu
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
python3 -m unittest discover -s tests/release
python3 scripts/release/package.py "$revision" "$check_dir/candidate.zip"
```

[Package](../scripts/release/package.py) verifies an archive of the exact commit,
including hidden files, independently of dirty or untracked files:

- It checks regular file paths, bytes, readability and the required SHA comment
  against Git.
- The output parent must exist and support hard links. Existing files and
  dangling links block creation.
- Success prints the SHA and output path. Failure exits nonzero and cleans
  temporary files.
- Keep the output directory stable and choose a new output path when retrying.

Exercise the candidate in disposable projects.

- Confirm the [file list](setup/standalone.md#expected-source-files) matches the
  approved commit. Check rejection of ZIPs with missing hidden files or
  incorrect commit bytes.
- Exercise [standalone setup](setup/standalone.md#adopt-selected-files) in new and
  existing projects with local guidance, licenses, settings and conflicting
  paths. Check the [default files](setup/standalone.md#default-files), guide links,
  opt-in templates, [upgrade and rollback](setup/standalone.md#upgrade-or-roll-back),
  retained rules and restored paths.
- Install the [manager](setup.md#manage-published-releases) as an isolated uv
  tool from the verified candidate. Check `workflow-kit --version` and
  `workflow-kit --help`, run the
  [locked tooling tests](contributing.md#development-checks) and rehearse
  install, version and host changes, rollback, migration, uninstall and eject.
  Repeat for Codex, Claude Code and both, with and without `--local-roles`. Use
  local fixture releases for the unpublished candidate and older verified
  releases for live checks.

Record the SHA and results and resolve failures before tagging.

For a manual alternative using Git and ZIP tools, create the candidate in a
new temporary directory.

```sh
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
git archive --format=zip --prefix=workflow-kit/ \
  --output="$check_dir/candidate.zip" "$revision"
```

Follow the [archive checks](setup/standalone.md#download-and-check-the-archive) before
extraction and require the SHA comment. Compare its relative file list with
`git ls-tree -r --name-only "$revision"` and each file with
`git show "$revision:<path>"`. Use the verified candidate as the adoption
and published-download reference. Delete unwanted candidates separately.

## Check the published downloads

Before an approved tag push, confirm the target contains the intended
[release workflow](../.github/workflows/release.yml). It runs on `v*` tag
pushes and skips deletions. It requires `vMAJOR.MINOR.PATCH` (decimal
components), checks lightweight or annotated tag provenance against the
event and fetched `origin/main`, selects Python 3.14 and runs the release
unittest suite before verifying the candidate and both GitHub ZIPs.

The workflow has read-only repository access, checks ZIPs as data, and
does not create tags, upload assets or publish. It runs after tagging. Require
a successful hosted run.

From the reviewed checkout with Python 3.14.x, Git and network access,
confirm the intended tag resolves to the approved SHA and run the live
comparison, substituting the tag and SHA.

```sh
revision='<approved full commit SHA>'
python3 scripts/release/verify_release.py patrickmediodia/workflow-kit v0.1.0 "$revision"
```

[Verification](../scripts/release/verify_release.py) checks both the tag and full-SHA
ZIPs against Git, allowing variations in root names and encoding. It reports
each result and exits nonzero on any failure. Alternatively, repeat the
[manual archive checks](setup/standalone.md#download-and-check-the-archive) for both URLs
and compare each extracted root with the verified candidate using `diff -r`.

Record the hosted run and live comparison results against the approved SHA.
Resolve failures before announcing the release.

## Release notes for the manager

If the release changes a skill, the notes must tell people who copied it to
update it together with the guides.

With publication approval and passing checks, publish a stable
`vMAJOR.MINOR.PATCH` release. Include exactly one line with its approved
40-character lowercase commit SHA. The tag must resolve to that SHA.

```text
Approved-Commit: <approved full commit SHA>
```

If a release needs a newer command, say so first in the notes and link to the
migration steps:

- The first release after v0.2.0 must tell users to
  [update the command](setup/manager.md#upgrade-from-v020-or-earlier) before the
  project.
- The first release after v0.3.0 must tell everyone on a project to update the
  command before the project selects that release for Claude Code or
  [keeps roles out of Git](setup.md#keep-roles-out-of-git). Older commands cannot
  read it afterwards.

Before announcing the release, use a verified manager to check it in a
disposable project.

- Confirm the release appears in `workflow-kit versions`.
- Preview installation with `--host codex claude`, check the selected SHA, hosts
  and files, then apply.
- Check offline `status`, the root entry and workflow links. Uninstall or eject.

Record the results. See the [manager setup guide](setup.md#manage-published-releases).

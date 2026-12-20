# Release Workflow Kit

Obtain explicit human approval before tagging or publishing.

## Check the candidate

Before tagging, use a checkout containing the approved `main` commit and set
`revision` to its full SHA. Create an isolated source archive and verify its
contents against that commit. From the repository root in a shell with Git,
`unzip` and standard file tools:

```sh
set -eu
revision='<approved full commit SHA>'
check_dir=$(mktemp -d)
git archive --format=zip --prefix=workflow-kit/ \
  --output="$check_dir/candidate.zip" "$revision"
unzip -t "$check_dir/candidate.zip"
unzip -z "$check_dir/candidate.zip"
unzip -q "$check_dir/candidate.zip" -d "$check_dir"
git ls-tree -r --name-only "$revision" | LC_ALL=C sort > "$check_dir/expected"
(cd "$check_dir/workflow-kit" && find . -type f | \
  sed 's|^./||' | LC_ALL=C sort) > "$check_dir/actual"
diff "$check_dir/expected" "$check_dir/actual"
while IFS= read -r path; do
  git show "$revision:$path" | cmp - "$check_dir/workflow-kit/$path"
done < "$check_dir/expected"
```

Compare the archive comment with the approved SHA and the file list with the
[expected source files](SETUP.md#expected-source-files) for this revision.
Exercise [setup](SETUP.md#adopt-selected-files) in a new project and in a project
with existing guidance, license, settings and a conflicting destination. Repeat
the archive check with a missing hidden GitHub template and with a readable ZIP of
a different commit containing the same paths to confirm that adoption stops.
Record the commit SHA, checks and failures in the release work record and
resolve failures before tagging.

## Check the published downloads

After publication, verify the tag resolves to the approved commit and repeat
the download, readability, revision comment and file-list checks with both
GitHub URLs in the [setup guide](SETUP.md#download-and-check-the-archive).
Compare each extracted root with the candidate using `diff -r`. Stop if the tag,
revision comments, paths or contents differ from the approved revision. A local
candidate check alone cannot establish that the live GitHub ZIP is correct.
Record the live checks against the same SHA before announcing the release.

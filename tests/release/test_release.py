"""Exercise release provenance and download verification using local Git."""

import io
import os
import pathlib
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock
import urllib.request
import warnings
import zipfile

from scripts.release import verify_release

ROOT = pathlib.Path(__file__).resolve().parents[2]


def workflow_script(step: str) -> str:
    """Read an inline shell block from the actual release workflow.

    Returns:
        The named step's run block with indentation and outer space removed.
    """
    workflow = (ROOT / ".github/workflows/release.yml").read_text()
    _, section = workflow.split(f"      - name: {step}\n", 1)
    _, block = section.split("        run: |\n", 1)
    return textwrap.dedent(block.split("\n      - name:", 1)[0]).strip()


def git(repo: pathlib.Path, *args: str) -> str:
    """Run Git in a temporary repository.

    Returns:
        Git's standard output stripped of surrounding whitespace.
    """
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()


class ReleaseTest(unittest.TestCase):
    """Verify workflow gates and source archives against actual Git objects."""

    def setUp(self) -> None:
        """Create a Git history with lightweight and annotated tags."""
        self.temp = tempfile.TemporaryDirectory(prefix="release test ")
        self.addCleanup(self.temp.cleanup)
        self.repo = pathlib.Path(self.temp.name) / "repository"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Release Test")
        git(self.repo, "config", "user.email", "release@example.test")
        git(self.repo, "config", "commit.gpgsign", "false")
        git(self.repo, "config", "tag.gpgsign", "false")
        self.files = {
            "README.md": b"original bytes\n",
            ".github/ISSUE_TEMPLATE/task.md": b"hidden template\n",
        }
        for name, contents in self.files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "Release commit")
        self.commit = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "tag", "v1.2.3")
        git(self.repo, "tag", "-a", "v1.2.4", "-m", "Annotated release")
        self.tag_object = git(self.repo, "rev-parse", "refs/tags/v1.2.4")
        git(self.repo, "update-ref", "refs/remotes/origin/main", self.commit)
        self.output = pathlib.Path(self.temp.name) / "output"

    def run_gate(
        self,
        step: str,
        *,
        ref: str = "refs/tags/v1.2.3",
        event_after: str | None = None,
        event_sha: str | None = None,
        repo: pathlib.Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Run an actual workflow gate with synthetic event inputs.

        Returns:
            The gate process with its exit status and captured streams.
        """
        env = os.environ | {
            "GITHUB_REF": ref,
            "GITHUB_SHA": event_sha or self.commit,
            "EVENT_AFTER": event_after or self.commit,
            "GITHUB_OUTPUT": str(self.output),
        }
        return subprocess.run(
            ["bash", "-eo", "pipefail", "-c", workflow_script(step)],
            cwd=repo or self.repo,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_version_gate(self) -> None:
        """Validate version tag, event refs and object IDs."""
        self.assertEqual(self.run_gate("Validate version tag").returncode, 0)
        for tag in ("v1", "v1.2.3-rc1", "v1.2.3/extra", "v1.2.3\n"):
            with self.subTest(tag=tag):
                result = self.run_gate(
                    "Validate version tag", ref=f"refs/tags/{tag}"
                )
                self.assertNotEqual(result.returncode, 0)
        for sha in ("deadbeef", "HEAD"):
            with self.subTest(sha=sha):
                result = self.run_gate("Validate version tag", event_after=sha)
                self.assertNotEqual(result.returncode, 0)

    def test_lightweight_and_annotated_tag(self) -> None:
        """Accept matching events for both supported tag types."""
        tags = (("v1.2.3", self.commit), ("v1.2.4", self.tag_object))
        for tag, object_id in tags:
            with self.subTest(tag=tag):
                result = self.run_gate(
                    "Verify tag provenance",
                    ref=f"refs/tags/{tag}",
                    event_after=object_id,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"commit={self.commit}", self.output.read_text())

    def test_annotated_tag_with_peeled_event(self) -> None:
        """Accept an annotated tag event carrying the peeled commit ID."""
        result = self.run_gate("Verify tag provenance", ref="refs/tags/v1.2.4")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_tag_reachable_from_newer_main(self) -> None:
        """Accept a tag reachable from a later main branch tip."""
        (self.repo / "README.md").write_bytes(b"new main version\n")
        git(self.repo, "commit", "-am", "Advance main")
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.repo, "checkout", "--detach", self.commit)
        result = self.run_gate("Verify tag provenance")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_wrong_event_or_tag(self) -> None:
        """Reject mismatched event object IDs and unknown or mismatched tags."""
        cases = (
            ("refs/tags/v1.2.3", "a" * 40, self.commit),
            ("refs/tags/v1.2.3", self.commit, "a" * 40),
            ("refs/tags/v0.0.0", self.commit, self.commit),
            ("refs/tags/v1.2.3", self.tag_object, self.commit),
        )
        for ref, event_after, event_sha in cases:
            with self.subTest(
                ref=ref, event_after=event_after, event_sha=event_sha
            ):
                result = self.run_gate(
                    "Verify tag provenance",
                    ref=ref,
                    event_after=event_after,
                    event_sha=event_sha,
                )
                self.assertNotEqual(result.returncode, 0)

    def test_off_main_and_wrong_checkout(self) -> None:
        """Reject unrelated commits and mismatched checkout revisions."""
        (self.repo / "README.md").write_text("different commit\n")
        git(self.repo, "commit", "-am", "Unapproved commit")
        other_commit = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "tag", "v9.9.9")
        result = self.run_gate("Verify tag provenance")
        self.assertNotEqual(result.returncode, 0)
        result = self.run_gate(
            "Verify tag provenance",
            ref="refs/tags/v9.9.9",
            event_after=other_commit,
            event_sha=other_commit,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("reachable from origin/main", result.stderr)

    def test_missing_main_and_shallow_history(self) -> None:
        """Require the main ref and full history for verification."""
        git(self.repo, "update-ref", "-d", "refs/remotes/origin/main")
        result = self.run_gate("Verify tag provenance")
        self.assertNotEqual(result.returncode, 0)
        shallow = pathlib.Path(self.temp.name) / "shallow"
        subprocess.run(
            ["git", "clone", "--depth", "1", self.repo.as_uri(), str(shallow)],
            capture_output=True,
            check=True,
        )
        result = self.run_gate("Verify tag provenance", repo=shallow)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Full Git history is required", result.stderr)

    def archive(
        self,
        files: list[tuple[str, bytes]],
        *,
        comment: bytes = b"",
        root: str = "unrelated-root-name",
    ) -> bytes:
        """Create a simulated GitHub ZIP with arbitrary members.

        Returns:
            The complete ZIP bytes, including the supplied archive comment.
        """
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.comment = comment
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Duplicate name:")
                for file, contents in files:
                    archive.writestr(f"{root}/{file}", contents)
        return output.getvalue()

    def run_release(self, downloads: list[bytes | Exception]) -> int:
        """Run the release CLI against the supplied simulated downloads.

        Returns:
            The exit status reported by the release command.
        """
        original_cwd = pathlib.Path.cwd()
        inputs = [
            io.BytesIO(value) if isinstance(value, bytes) else value
            for value in downloads
        ]
        arguments = ["verify_release.py", "owner/repo", "v1.2.3", self.commit]
        os.chdir(self.repo)
        try:
            with (
                mock.patch.object(sys, "argv", arguments),
                mock.patch.object(
                    urllib.request, "urlopen", side_effect=inputs
                ) as opener,
            ):
                status = verify_release.main()
        finally:
            os.chdir(original_cwd)
        if status == 0:
            base = "https://github.com/owner/repo/archive"
            self.assertEqual(
                [call.args[0] for call in opener.call_args_list],
                [
                    f"{base}/refs/tags/v1.2.3.zip",
                    f"{base}/{self.commit}.zip",
                ],
            )
        return status

    def test_direct_command_from_another_repository(self) -> None:
        """Load the sibling package tool when invoked by absolute path."""
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/release/verify_release.py"),
                "--help",
            ],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("repository", result.stdout)
        self.assertIn("tag", result.stdout)
        self.assertIn("commit", result.stdout)

    def test_both_downloads_verified(self) -> None:
        """Verify candidate, tag and SHA archives with differing root names."""
        files = list(self.files.items())
        tag_zip = self.archive(files, root="tag-root")
        sha_zip = self.archive(
            files, root="sha-root", comment=self.commit.encode()
        )
        self.assertEqual(
            self.run_release([tag_zip, sha_zip]),
            0,
        )

    def test_invalid_downloads(self) -> None:
        """Reject invalid archives or download failures at either URL."""
        files = list(self.files.items())
        valid = self.archive(files)
        altered_files = [("README.md", b"wrong")] + files[1:]
        invalid: dict[str, bytes | Exception] = {
            "missing hidden file": self.archive(files[:1]),
            "extra file": self.archive(files + [("extra", b"extra")]),
            "duplicate entry": self.archive(files + files[:1]),
            "unsafe entry": self.archive(files + [("../unsafe", b"bad")]),
            "altered bytes": self.archive(altered_files),
            "wrong comment": self.archive(files, comment=b"a" * 40),
            "corrupt ZIP": b"not a ZIP",
            "download failure": OSError("simulated network failure"),
        }
        for label, bad in invalid.items():
            cases: tuple[list[bytes | Exception], ...] = ([bad], [valid, bad])
            for downloads in cases:
                with self.subTest(label=label, download=len(downloads)):
                    self.assertNotEqual(self.run_release(downloads), 0)

    def test_wrong_revision_with_same_paths(self) -> None:
        """Reject a different revision even when the file set matches."""
        (self.repo / "README.md").write_bytes(b"different revision\n")
        git(self.repo, "commit", "-am", "Different revision")
        wrong = subprocess.run(
            ["git", "archive", "--format=zip", "--prefix=wrong/", "HEAD"],
            cwd=self.repo,
            capture_output=True,
            check=True,
        ).stdout
        # Remove the comment so rejection requires checking the content.
        archive = io.BytesIO(wrong)
        with zipfile.ZipFile(archive, "a") as zipped:
            zipped.comment = b""
        self.assertNotEqual(self.run_release([archive.getvalue()]), 0)


if __name__ == "__main__":
    unittest.main()

"""Source ZIP packaging and verification against temporary Git repositories."""

from __future__ import annotations

import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

from scripts.release import package

SCRIPTS = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "release"


class PackageTest(unittest.TestCase):
    """Exercise the package command and the shared ZIP verifier."""

    def setUp(self) -> None:
        """Create and enter a temporary repository with committed files."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = pathlib.Path(temporary.name)
        self.repo = self.directory / "kit checkout"
        self.repo.mkdir()
        self.addCleanup(os.chdir, pathlib.Path.cwd())
        os.chdir(self.repo)
        self.git("init", "-q")
        self.git("config", "user.email", "tester@example.com")
        self.git("config", "user.name", "Tester")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "tag.gpgsign", "false")
        self.files = {
            "README.md": b"Original readme\n",
            ".github/ISSUE_TEMPLATE/task.md": b"Issue template\n",
            ".github/pull_request_template.md": b"Pull request template\n",
            "space in name.txt": b"\x00\x01\xff\x00",
        }
        for name, contents in self.files.items():
            path = pathlib.Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        self.git("add", ".")
        self.git("commit", "-qm", "Initial content")
        self.commit = self.git("rev-parse", "HEAD").strip()
        self.output = self.directory / "candidate output.zip"

    def git(self, *args: str) -> str:
        """Run Git in the fixture repository.

        Returns:
            Git's standard output with trailing whitespace preserved.
        """
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=True
        ).stdout

    def run_package(self, revision: str) -> subprocess.CompletedProcess[str]:
        """Invoke the CLI with the fixture output path.

        Returns:
            The exit status and captured streams of the package command.
        """
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "package.py"),
                revision,
                str(self.output),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def write_archive(
        self,
        entries: list[tuple[str | zipfile.ZipInfo, bytes]],
        *,
        comment: bytes = b"",
    ) -> None:
        """Create a test ZIP with explicit contents and optional comment."""
        with zipfile.ZipFile(self.output, "w") as archive:
            archive.comment = comment
            for name, contents in entries:
                archive.writestr(name, contents)

    def valid_entries(self) -> list[tuple[str | zipfile.ZipInfo, bytes]]:
        """Produce archive entries with an arbitrary enclosing root.

        Returns:
            Pairs of archive paths and the corresponding fixture bytes.
        """
        return [
            (f"renamed kit/{name}", data) for name, data in self.files.items()
        ]

    def test_package_exact_commit_ignores_checkout(self) -> None:
        """Pack committed bytes only, including hidden GitHub templates."""
        pathlib.Path("README.md").write_bytes(b"Modified readme\n")
        pathlib.Path(".github/pull_request_template.md").unlink()
        pathlib.Path("local file.txt").write_bytes(b"Untracked\n")
        self.git("add", "README.md")
        result = self.run_package(self.commit)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.commit, result.stdout)
        self.assertIn(str(self.output), result.stdout)
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(archive.comment, self.commit.encode("ascii"))
            self.assertIsNone(archive.testzip())
            actual = {
                info.filename.split("/", 1)[1]: archive.read(info)
                for info in archive.infolist()
                if not info.is_dir()
            }
            self.assertEqual(self.files, actual)
        package.verify_archive(self.output, self.commit, require_comment=True)

    def test_package_past_commit(self) -> None:
        """A historical commit is selected even if HEAD has moved."""
        pathlib.Path("README.md").write_bytes(b"New commit\n")
        self.git("commit", "-qam", "Change readme")
        result = self.run_package(self.commit)
        self.assertEqual(result.returncode, 0, result.stderr)
        package.verify_archive(self.output, self.commit, require_comment=True)

    def test_reject_invalid_revisions(self) -> None:
        """Reject abbreviations, refs, unavailable objects and non-commits."""
        self.git("tag", "-a", "v1.0.0", "-m", "test tag")
        revisions = (
            self.commit[:12],
            "HEAD",
            "f" * len(self.commit),
            "g" * len(self.commit),
            self.git("rev-parse", "HEAD:README.md").strip(),
            self.git("rev-parse", "HEAD^{tree}").strip(),
            self.git("rev-parse", "v1.0.0").strip(),
        )
        for revision in revisions:
            with self.subTest(revision=revision):
                result = self.run_package(revision)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.output.exists())

    def test_partial_clone_rejects_missing_objects(self) -> None:
        """Neither packaging nor verification fetches missing Git objects."""
        self.git("config", "uploadpack.allowFilter", "true")
        self.git("config", "uploadpack.allowAnySHA1InWant", "true")
        missing_blob = self.git("rev-parse", "HEAD:README.md").strip()
        clone = self.directory / "partial clone"
        with mock.patch.dict(
            os.environ, {"GIT_NO_LAZY_FETCH": "0", "GIT_ALLOW_PROTOCOL": "file"}
        ):
            self.git(
                "clone",
                "--no-checkout",
                "--filter=blob:none",
                self.repo.as_uri(),
                str(clone),
            )
            os.chdir(clone)
            missing = self.git(
                "rev-list", "--objects", "--missing=print", self.commit
            )
            self.assertIn(f"?{missing_blob}", missing.splitlines())

            result = self.run_package(self.commit)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.output.exists())
            self.assertCountEqual(self.directory.iterdir(), [self.repo, clone])
            self.assertEqual(
                missing,
                self.git(
                    "rev-list", "--objects", "--missing=print", self.commit
                ),
            )

            self.write_archive(self.valid_entries())
            contents = self.output.read_bytes()
            with self.assertRaises(ValueError):
                package.verify_archive(self.output, self.commit)
            self.assertEqual(self.output.read_bytes(), contents)
            self.assertEqual(
                missing,
                self.git(
                    "rev-list", "--objects", "--missing=print", self.commit
                ),
            )

    def test_existing_output_remains(self) -> None:
        """An existing file, directory or dangling symlink is preserved."""
        self.output.write_bytes(b"Keep this")
        self.assertNotEqual(self.run_package(self.commit).returncode, 0)
        self.assertEqual(self.output.read_bytes(), b"Keep this")
        self.output.unlink()
        self.output.mkdir()
        self.assertNotEqual(self.run_package(self.commit).returncode, 0)
        self.assertTrue(self.output.is_dir())
        self.output.rmdir()
        missing = self.directory / "missing"
        self.output.symlink_to(missing)
        self.assertNotEqual(self.run_package(self.commit).returncode, 0)
        self.assertEqual(self.output.readlink(), missing)
        self.assertFalse(missing.exists())

    def test_output_created_concurrently(self) -> None:
        """Preserve a destination created after preflight."""
        real_link = os.link

        def concurrent_creation(
            source: pathlib.Path, target: pathlib.Path
        ) -> None:
            target.write_bytes(b"Other process's output")
            real_link(source, target)

        with (
            mock.patch.object(os, "link", side_effect=concurrent_creation),
            self.assertRaises(FileExistsError),
        ):
            package.package_commit(self.commit, self.output)
        self.assertEqual(self.output.read_bytes(), b"Other process's output")
        self.assertCountEqual(
            self.directory.iterdir(), [self.repo, self.output]
        )

    def test_failed_verification_leaves_no_output(self) -> None:
        """Detect actual Git archive differences and clean temporary files."""
        pathlib.Path(".gitattributes").write_text("README.md export-ignore\n")
        self.git("add", ".gitattributes")
        self.git("commit", "-qm", "Export ignore")
        commit = self.git("rev-parse", "HEAD").strip()
        result = self.run_package(commit)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing archive files", result.stderr)
        self.assertCountEqual(self.directory.iterdir(), [self.repo])

    def test_different_root_directory_and_optional_comment(self) -> None:
        """GitHub-style root and omitted directory entries are allowed."""
        entries = self.valid_entries()
        self.write_archive(entries)
        package.verify_archive(self.output, self.commit)
        with self.assertRaisesRegex(ValueError, "comment"):
            package.verify_archive(
                self.output, self.commit, require_comment=True
            )
        self.write_archive(entries, comment=self.commit.encode("ascii"))
        package.verify_archive(self.output, self.commit, require_comment=True)
        self.write_archive(entries, comment=b"bad sha")
        with self.assertRaisesRegex(ValueError, "comment"):
            package.verify_archive(self.output, self.commit)

    def test_directory_entries(self) -> None:
        """GitHub-style explicit directory entries are also allowed."""
        self.write_archive(
            self.valid_entries()
            + [("renamed kit/", b""), ("renamed kit/.github/", b"")]
        )
        package.verify_archive(self.output, self.commit)

    def test_missing_hidden_file(self) -> None:
        """Fail when a GitHub template is omitted."""
        entries = [
            (name, data)
            for name, data in self.valid_entries()
            if name != "renamed kit/.github/pull_request_template.md"
        ]
        self.write_archive(entries)
        with self.assertRaisesRegex(ValueError, "Missing archive files"):
            package.verify_archive(self.output, self.commit)

    def test_altered_bytes(self) -> None:
        """Matching filenames and comments are insufficient for verification."""
        entries = self.valid_entries()
        entries[0] = ("renamed kit/README.md", b"Other revision content\n")
        self.write_archive(entries, comment=self.commit.encode("ascii"))
        with self.assertRaisesRegex(ValueError, "Archive content differs"):
            package.verify_archive(self.output, self.commit)

    def test_unsafe_and_extra_entries(self) -> None:
        """Reject extra paths, multiple roots and unsafe or special members."""
        symlink = zipfile.ZipInfo("renamed kit/link")
        symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
        cases = (
            ("renamed kit/extra", b""),
            ("renamed kit/extra-dir/", b""),
            ("renamed kit/../escape", b""),
            ("renamed kit/.. /escape", b""),
            ("renamed kit/.//file", b""),
            ("/root/file", b""),
            ("C:/root/file", b""),
            ("renamed kit\\file", b""),
            ("second root/", b""),
            (symlink, b"../README.md"),
        )
        for extra in cases:
            with self.subTest(extra=extra):
                self.write_archive(self.valid_entries() + [extra])
                with self.assertRaises(ValueError):
                    package.verify_archive(self.output, self.commit)

    def test_null_in_member_name(self) -> None:
        """Inspect the original ZIP name before zipfile truncates NULs."""
        self.write_archive(self.valid_entries())
        contents = self.output.read_bytes().replace(
            b"renamed kit/README.md", b"renamed kit/README\0md"
        )
        self.output.write_bytes(contents)
        with self.assertRaisesRegex(ValueError, "Unsafe archive path"):
            package.verify_archive(self.output, self.commit)

    def test_duplicate_path(self) -> None:
        """Reject duplicate archive members even with matching content."""
        entries = self.valid_entries()
        with self.assertWarns(UserWarning):
            self.write_archive(entries + entries[:1])
        with self.assertRaisesRegex(ValueError, "Duplicate archive entry"):
            package.verify_archive(self.output, self.commit)

    def test_corrupt_archive(self) -> None:
        """Both invalid container bytes and bad member CRCs fail."""
        self.output.write_bytes(b"Not ZIP data")
        with self.assertRaises(zipfile.BadZipFile):
            package.verify_archive(self.output, self.commit)
        self.write_archive(self.valid_entries())
        raw_zip = self.output.read_bytes()
        self.output.write_bytes(
            raw_zip.replace(b"Original readme", b"Altered  readme")
        )
        with self.assertRaises(zipfile.BadZipFile):
            package.verify_archive(self.output, self.commit)

    def test_verification_messages_and_order(self) -> None:
        """Name the first failed check, with the comment checked first."""
        valid = self.valid_entries()
        readme = "renamed kit/README.md"
        rest = [entry for entry in valid if entry[0] != readme]
        folder = "renamed kit/.github/"
        cases: tuple[
            tuple[str, list[tuple[str | zipfile.ZipInfo, bytes]]], ...
        ] = (
            ("Nonempty directory entry: .github", [*valid, (folder, b"x")]),
            (
                "Unexpected archive directory: extra",
                [*valid, ("renamed kit/extra/", b"x")],
            ),
            (
                "Unexpected archive file: renamed kit/extra",
                [*valid, ("renamed kit/extra", b"")],
            ),
            ("Archive content differs: README.md", [*rest, (readme, b"other")]),
            (
                "A ZIP must have exactly one enclosing root directory",
                [*rest, ("second root/", b"")],
            ),
            (
                "A ZIP must have exactly one enclosing root directory",
                [],
            ),
            (
                (
                    "Missing archive files: .github/ISSUE_TEMPLATE/task.md, "
                    ".github/pull_request_template.md, README.md, "
                    "space in name.txt"
                ),
                [("renamed kit/", b"")],
            ),
        )
        for message, entries in cases:
            with self.subTest(message=message):
                self.write_archive(entries)
                with self.assertRaises(ValueError) as error:
                    package.verify_archive(self.output, self.commit)
                self.assertEqual(str(error.exception), message)
        self.write_archive([(folder, b"x")], comment=b"bad sha")
        with self.assertRaises(ValueError) as error:
            package.verify_archive(self.output, self.commit)
        self.assertEqual(
            str(error.exception), "ZIP comment does not match the commit SHA"
        )

    def test_verification_checks_the_revision_first(self) -> None:
        """A malformed revision is refused without opening the archive."""
        with self.assertRaisesRegex(ValueError, "full commit SHA"):
            package.verify_archive(self.output, "HEAD")


if __name__ == "__main__":
    unittest.main()

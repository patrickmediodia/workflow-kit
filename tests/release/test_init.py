"""Exercise the offline init command against extracted source trees."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
import contextlib
import io
import os
import pathlib
import runpy
import shutil
import subprocess
import sys
import tempfile
from typing import BinaryIO, Literal, cast
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = {
    "AGENTS.md": "AGENTS.md",
    "LICENSE.workflow-kit": "LICENSE",
    "workflow/README.md": "workflow/README.md",
    "workflow/approvals.md": "workflow/approvals.md",
    "workflow/artifacts.md": "workflow/artifacts.md",
    "workflow/delegation.md": "workflow/delegation.md",
    "workflow/handoff.md": "workflow/handoff.md",
    "workflow/implementation.md": "workflow/implementation.md",
    **{
        path: path
        for path in (
            "workflow/lenses/architecture.md",
            "workflow/lenses/compatibility.md",
            "workflow/lenses/correctness.md",
            "workflow/lenses/performance.md",
            "workflow/lenses/reliability.md",
            "workflow/lenses/security.md",
            "workflow/lenses/testing.md",
            "workflow/lenses/usability.md",
        )
    },
    "workflow/planning.md": "workflow/planning.md",
    "workflow/publication.md": "workflow/publication.md",
    "workflow/review.md": "workflow/review.md",
    "workflow/risk.md": "workflow/risk.md",
    "workflow/testing.md": "workflow/testing.md",
    "workflow/verification.md": "workflow/verification.md",
}
TEMPLATES = {
    "workflow/templates/dispatch.md": "workflow/templates/dispatch.md",
    "workflow/templates/handoff.md": "workflow/templates/handoff.md",
    "workflow/templates/review.md": "workflow/templates/review.md",
}
GITHUB = {
    ".github/ISSUE_TEMPLATE/task.md": ".github/ISSUE_TEMPLATE/task.md",
    ".github/pull_request_template.md": ".github/pull_request_template.md",
}
CODEX_GITHUB_RULES = ".codex/rules/workflow-kit-github-reads.rules"
CODEX = {CODEX_GITHUB_RULES: CODEX_GITHUB_RULES}


class InitTest(unittest.TestCase):
    """Isolate each scenario from the checkout and other projects."""

    def setUp(self) -> None:
        """Copy the selected kit files into a temporary extracted tree."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name).resolve()
        self.kit = self.root / "renamed extracted kit"
        for relative in [
            *BASE.values(),
            *TEMPLATES.values(),
            *GITHUB.values(),
            *CODEX.values(),
            "scripts/init.py",
        ]:
            destination = self.kit / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, destination)
        # Even when the source contains a workflow, it is never selected.
        workflow = self.kit / ".github/workflows/release.yml"
        workflow.parent.mkdir()
        workflow.write_text("name: release", encoding="utf-8")
        extra_guide = self.kit / "workflow/extra.md"
        extra_guide.write_text("Unselected guidance", encoding="utf-8")
        self.project = self.root / "new project"

    def run_init(
        self, *flags: str, project: pathlib.Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Run the extracted script with no Git or Python tools on PATH.

        Returns:
            The process result with its exit status and captured streams.
        """
        return subprocess.run(
            [
                sys.executable,
                str(self.kit / "scripts/init.py"),
                str(self.project if project is None else project),
                *flags,
            ],
            cwd=self.root,
            env={**os.environ, "PATH": ""},
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_selection(self, expected: dict[str, str]) -> None:
        """Check the entire project file set and each file's bytes."""
        actual = {
            path.relative_to(self.project).as_posix()
            for path in self.project.rglob("*")
            if path.is_file()
        }
        self.assertEqual(actual, set(expected))
        for destination, source in expected.items():
            self.assertEqual(
                (self.project / destination).read_bytes(),
                (self.kit / source).read_bytes(),
            )

    def test_workflow_inventory(self) -> None:
        """Every workflow file is either a default guide or a template."""
        self.assertEqual(
            {
                path.relative_to(ROOT).as_posix()
                for path in (ROOT / "workflow").rglob("*")
                if path.is_file()
            },
            {
                path
                for path in (*BASE.values(), *TEMPLATES.values())
                if path.startswith("workflow/")
            },
        )

    def test_preview_then_default_apply_and_repeat(self) -> None:
        """Preview writes nothing; repeat application skips identical files."""
        before = set(self.root.rglob("*"))
        preview = self.run_init()
        self.assertEqual(preview.returncode, 0, preview.stderr)
        for path in BASE:
            self.assertIn(f"Add: {self.project / path}", preview.stdout)
        self.assertEqual(set(self.root.rglob("*")), before)

        applied = self.run_init("--apply", project=pathlib.Path("new project"))
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assert_selection(BASE)
        metadata = {
            path: path.stat().st_mtime_ns for path in self.project.rglob("*")
        }
        repeated = self.run_init("--apply")
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        for path in BASE:
            self.assertIn(f"Identical: {self.project / path}", repeated.stdout)
        self.assertEqual(
            {path: path.stat().st_mtime_ns for path in self.project.rglob("*")},
            metadata,
        )
        self.assert_selection(BASE)
        self.assertFalse((self.kit / "scripts/__pycache__").exists())

    def test_optional_flags(self) -> None:
        """Each flag selects its own files, alone and in combination."""
        cases = (
            (("--templates",), {**BASE, **TEMPLATES}),
            (("--github",), {**BASE, **GITHUB}),
            (("--templates", "--github"), {**BASE, **TEMPLATES, **GITHUB}),
            (("--codex-github-reads",), {**BASE, **CODEX}),
            (
                ("--templates", "--github", "--codex-github-reads"),
                {**BASE, **TEMPLATES, **GITHUB, **CODEX},
            ),
        )
        for index, (flags, expected) in enumerate(cases):
            with self.subTest(flags=flags):
                self.project = self.root / f"project {index}"
                preview = self.run_init(*flags)
                self.assertEqual(preview.returncode, 0, preview.stderr)
                self.assertFalse(self.project.exists())
                for destination, source in expected.items():
                    self.assertIn(
                        f"{self.project / destination} <- {self.kit / source}",
                        preview.stdout,
                    )
                result = self.run_init(*flags, "--apply")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_selection(expected)

    def test_codex_rules_adoption_and_repeat(self) -> None:
        """Add the policy to an existing adoption without touching settings."""
        self.assertEqual(self.run_init("--apply").returncode, 0)
        local = {
            ".codex/config.toml": b'approval_policy = "on-request"\n',
            ".codex/rules/local.rules": b"# Existing local rules\n",
        }
        for name, contents in local.items():
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        before = set(self.project.rglob("*"))
        preview = self.run_init("--codex-github-reads")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn(
            f"Add: {self.project / CODEX_GITHUB_RULES}", preview.stdout
        )
        self.assertEqual(set(self.project.rglob("*")), before)

        result = self.run_init("--codex-github-reads", "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        policy = self.project / CODEX_GITHUB_RULES
        self.assertEqual(
            policy.read_bytes(), (self.kit / CODEX_GITHUB_RULES).read_bytes()
        )
        self.assertEqual(set(self.project.rglob("*")), before | {policy})
        metadata = {
            path: path.stat().st_mtime_ns for path in self.project.rglob("*")
        }
        repeated = self.run_init("--codex-github-reads", "--apply")
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertIn(f"Identical: {policy}", repeated.stdout)
        self.assertEqual(
            {path: path.stat().st_mtime_ns for path in self.project.rglob("*")},
            metadata,
        )
        for name, contents in local.items():
            self.assertEqual((self.project / name).read_bytes(), contents)

    def test_codex_conflict_blocks_selected_adoption(self) -> None:
        """A local policy at the selected path blocks all additions."""
        policy = self.project / CODEX_GITHUB_RULES
        policy.parent.mkdir(parents=True)
        policy.write_bytes(b"# Customized policy\n")
        before = set(self.project.rglob("*"))
        for flags in ((), ("--apply",)):
            result = self.run_init("--codex-github-reads", *flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"Conflict: {policy}", result.stdout)
            self.assertEqual(set(self.project.rglob("*")), before)
            self.assertEqual(policy.read_bytes(), b"# Customized policy\n")

        result = self.run_init("--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(policy.read_bytes(), b"# Customized policy\n")

    def test_missing_codex_rules_source(self) -> None:
        """Require the optional policy source only when selected."""
        (self.kit / CODEX_GITHUB_RULES).unlink()
        result = self.run_init("--codex-github-reads", "--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            f"Missing kit source: {self.kit / CODEX_GITHUB_RULES}",
            result.stderr,
        )
        self.assertFalse(self.project.exists())
        result = self.run_init("--github", "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_selection({**BASE, **GITHUB})

    def test_multiple_conflicts_block_all_additions(self) -> None:
        """Existing custom files block preview and apply, even after merging."""
        self.project.mkdir()
        custom = {
            "AGENTS.md": b"Existing guidance",
            "LICENSE.workflow-kit": b"Existing notice",
            "workflow/README.md": b"Existing workflow",
            "workflow/implementation.md": b"Local implementation guide",
            "workflow/testing.md": b"Local testing guide",
            "workflow/lenses/security.md": b"Local security lens",
            "workflow/templates/handoff.md": b"Local handoff",
        }
        for name, contents in custom.items():
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        local_doc = self.project / "workflow/local.md"
        local_doc.write_bytes(b"Local documentation")
        existing_license = self.project / "LICENSE"
        existing_license.write_bytes(b"Project license")
        identical = self.project / "workflow/templates/dispatch.md"
        shutil.copyfile(self.kit / "workflow/templates/dispatch.md", identical)
        before = set(self.project.rglob("*"))
        for flags in ((), ("--apply",)):
            result = self.run_init("--templates", "--github", *flags)
            self.assertNotEqual(result.returncode, 0)
            for name in custom:
                source = {**BASE, **TEMPLATES}[name]
                self.assertIn(
                    f"Conflict: {self.project / name} <- {self.kit / source}",
                    result.stdout,
                )
            self.assertIn(f"Identical: {identical}", result.stdout)
            self.assertIn("manually", result.stderr)
            self.assertIn("docs/setup.md", result.stderr)
            self.assertEqual(set(self.project.rglob("*")), before)
            for name, contents in custom.items():
                self.assertEqual((self.project / name).read_bytes(), contents)
            self.assertEqual(existing_license.read_bytes(), b"Project license")
            self.assertEqual(local_doc.read_bytes(), b"Local documentation")
        merged = self.project / "AGENTS.md"
        merged.write_bytes(
            custom["AGENTS.md"] + (self.kit / "AGENTS.md").read_bytes()
        )
        result = self.run_init("--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"Conflict: {merged}", result.stdout)

    def test_existing_unselected_files_are_preserved(self) -> None:
        """Custom project files outside the selected paths remain untouched."""
        self.project.mkdir()
        (self.project / "LICENSE").write_bytes(b"Project license")
        (self.project / "other.txt").write_bytes(b"Other")
        local_doc = self.project / "workflow/local.md"
        local_doc.parent.mkdir(parents=True)
        local_doc.write_bytes(b"Local documentation")
        shutil.copyfile(self.kit / "AGENTS.md", self.project / "AGENTS.md")
        result = self.run_init("--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Identical: {self.project / 'AGENTS.md'}", result.stdout)
        self.assertEqual(
            (self.project / "LICENSE").read_bytes(), b"Project license"
        )
        self.assertEqual((self.project / "other.txt").read_bytes(), b"Other")
        self.assertEqual(local_doc.read_bytes(), b"Local documentation")
        for destination, source in BASE.items():
            self.assertEqual(
                (self.project / destination).read_bytes(),
                (self.kit / source).read_bytes(),
            )

    def test_missing_sources_prevent_creation(self) -> None:
        """Require all selected sources even for identical destinations."""
        license_bytes = (self.kit / "LICENSE").read_bytes()
        (self.kit / "workflow/templates/review.md").unlink()
        (self.kit / "workflow/testing.md").unlink()
        lens = self.kit / "workflow/lenses/correctness.md"
        lens.unlink()
        (self.kit / "LICENSE").unlink()
        for flags in ((), ("--apply",)):
            result = self.run_init("--templates", *flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing kit source", result.stderr)
            self.assertIn(
                str(self.kit / "workflow/templates/review.md"), result.stderr
            )
            self.assertIn(str(self.kit / "workflow/testing.md"), result.stderr)
            self.assertIn(str(lens), result.stderr)
            self.assertIn(str(self.kit / "LICENSE"), result.stderr)
            self.assertFalse(self.project.exists())

        self.project.mkdir()
        (self.project / "LICENSE.workflow-kit").write_bytes(license_bytes)
        result = self.run_init("--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing kit source", result.stderr)
        self.assertFalse((self.project / "AGENTS.md").exists())

    def test_missing_default_guide_blocks_selection(self) -> None:
        """A missing required guide blocks even with its matching local copy."""
        guide = "workflow/verification.md"
        destination = self.project / guide
        destination.parent.mkdir(parents=True)
        shutil.copyfile(self.kit / guide, destination)
        contents = destination.read_bytes()
        (self.kit / guide).unlink()
        before = set(self.project.rglob("*"))
        for flags in ((), ("--apply",)):
            result = self.run_init(*flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(
                f"Missing kit source: {self.kit / guide}", result.stderr
            )
            self.assertEqual(set(self.project.rglob("*")), before)
            self.assertEqual(destination.read_bytes(), contents)

    def test_invalid_source_type(self) -> None:
        """A selected directory is not a valid source file."""
        for name in ("AGENTS.md", "workflow/verification.md"):
            source = self.kit / name
            source.unlink()
            source.mkdir()
        for flags in ((), ("--apply",)):
            result = self.run_init(*flags)
            self.assertNotEqual(result.returncode, 0)
            for name in ("AGENTS.md", "workflow/verification.md"):
                self.assertIn(
                    f"Expected a regular file: {self.kit / name}", result.stderr
                )
            self.assertFalse(self.project.exists())

    def test_conflicting_destination_types(self) -> None:
        """Reject a file in a directory position and a directory file target."""
        templates = self.project / "workflow/templates"
        templates.parent.mkdir(parents=True)
        templates.write_bytes(b"File")
        (self.project / "AGENTS.md").mkdir()
        result = self.run_init("--templates", "--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected a directory", result.stderr)
        self.assertIn("Expected a regular file", result.stderr)
        self.assertFalse((self.project / "LICENSE.workflow-kit").exists())

    def test_conflicting_guide_destination_types(self) -> None:
        """Block an index directory and a regular file in the lens path."""
        index = self.project / "workflow/README.md"
        index.mkdir(parents=True)
        lenses = self.project / "workflow/lenses"
        lenses.write_bytes(b"Existing file")
        before = set(self.project.rglob("*"))
        for flags in ((), ("--apply",)):
            result = self.run_init(*flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"Expected a regular file: {index}", result.stderr)
            self.assertIn(f"Expected a directory: {lenses}", result.stderr)
            self.assertEqual(set(self.project.rglob("*")), before)
            self.assertEqual(lenses.read_bytes(), b"Existing file")

    def test_workflow_file_blocks_selection(self) -> None:
        """Keep a project file that has the name of the workflow folder."""
        self.project.mkdir()
        workflow = self.project / "workflow"
        workflow.write_bytes(b"Existing file")
        for flags in ((), ("--apply",)):
            result = self.run_init(*flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"Expected a directory: {workflow}", result.stderr)
            self.assertEqual(set(self.project.rglob("*")), {workflow})
            self.assertEqual(workflow.read_bytes(), b"Existing file")

    def test_invalid_project_parent(self) -> None:
        """A project path cannot descend through an existing regular file."""
        self.project.write_bytes(b"File")
        result = self.run_init("--apply", project=self.project / "child")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected a directory", result.stderr)
        self.assertEqual(self.project.read_bytes(), b"File")

    def make_symlink(
        self, path: pathlib.Path, target: pathlib.Path, *, directory: bool
    ) -> None:
        """Create links where the platform permits unprivileged symlinks."""
        try:
            path.symlink_to(target, target_is_directory=directory)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Symlinks unavailable: {error}")

    def test_codex_destination_symlinks(self) -> None:
        """Reject both a rules directory link and a policy file link."""
        external = self.root / "external rules"
        external.mkdir()
        source = external / pathlib.Path(CODEX_GITHUB_RULES).name
        shutil.copyfile(self.kit / CODEX_GITHUB_RULES, source)
        policy = self.project / CODEX_GITHUB_RULES
        policy.parent.parent.mkdir(parents=True)
        self.make_symlink(policy.parent, external, directory=True)
        result = self.run_init("--codex-github-reads", "--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"Symlink is not allowed: {policy.parent}", result.stderr)
        self.assertFalse((self.project / "AGENTS.md").exists())

        policy.parent.unlink()
        policy.parent.mkdir()
        self.make_symlink(policy, source, directory=False)
        result = self.run_init("--codex-github-reads", "--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"Symlink is not allowed: {policy}", result.stderr)
        self.assertFalse((self.project / "AGENTS.md").exists())
        self.assertEqual(
            source.read_bytes(), (self.kit / CODEX_GITHUB_RULES).read_bytes()
        )

    def test_source_symlink_and_linked_directory(self) -> None:
        """Reject selected symlinks in leaf and directory components."""
        source = self.kit / "AGENTS.md"
        reference = self.root / "reference"
        source.rename(reference)
        self.make_symlink(source, reference, directory=False)
        templates = self.kit / "workflow/templates"
        external = self.root / "external templates"
        templates.rename(external)
        self.make_symlink(templates, external, directory=True)
        result = self.run_init("--templates", "--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"Symlink is not allowed: {source}", result.stderr)
        self.assertIn(f"Symlink is not allowed: {templates}", result.stderr)
        self.assertFalse(self.project.exists())

    def test_destination_symlinks_including_dangling_links(self) -> None:
        """Reject identical, dangling and directory links without writes."""
        self.project.mkdir()
        self.make_symlink(
            self.project / "AGENTS.md", self.kit / "AGENTS.md", directory=False
        )
        dangling = self.root / "absent target"
        self.make_symlink(
            self.project / "LICENSE.workflow-kit", dangling, directory=False
        )
        outside = self.root / "outside"
        outside.mkdir()
        templates = self.project / "workflow/templates"
        templates.parent.mkdir()
        self.make_symlink(templates, outside, directory=True)
        before = set(self.root.rglob("*"))
        for flags in ((), ("--apply",)):
            result = self.run_init("--templates", "--github", *flags)
            self.assertNotEqual(result.returncode, 0)
            for name in (
                "AGENTS.md",
                "LICENSE.workflow-kit",
                "workflow/templates",
            ):
                self.assertIn(
                    f"Symlink is not allowed: {self.project / name}",
                    result.stderr,
                )
            self.assertEqual(set(self.root.rglob("*")), before)
            self.assertFalse(dangling.exists())

    def test_guide_source_symlinks(self) -> None:
        """Reject a linked workflow index and linked guide directories."""
        index = self.kit / "workflow/README.md"
        reference = self.root / "index"
        index.rename(reference)
        self.make_symlink(index, reference, directory=False)
        lenses = self.kit / "workflow/lenses"
        workflow = self.kit / "workflow"
        for directory, linked in (
            (lenses, (index, lenses)),
            (workflow, (workflow,)),
        ):
            external = self.root / f"external {directory.name}"
            directory.rename(external)
            self.make_symlink(directory, external, directory=True)
            for flags in ((), ("--apply",)):
                result = self.run_init(*flags)
                self.assertNotEqual(result.returncode, 0)
                for path in linked:
                    self.assertIn(
                        f"Symlink is not allowed: {path}", result.stderr
                    )
                self.assertFalse(self.project.exists())

    def test_guide_destination_symlinks(self) -> None:
        """Reject linked guide destinations even if contents already match."""
        index = self.project / "workflow/README.md"
        index.parent.mkdir(parents=True)
        self.make_symlink(
            index, self.kit / "workflow/README.md", directory=False
        )
        lenses = self.project / "workflow/lenses"
        outside = self.root / "outside lenses"
        outside.mkdir()
        self.make_symlink(lenses, outside, directory=True)
        before = set(self.root.rglob("*"))
        for flags in ((), ("--apply",)):
            result = self.run_init(*flags)
            self.assertNotEqual(result.returncode, 0)
            for path in (index, lenses):
                self.assertIn(f"Symlink is not allowed: {path}", result.stderr)
            self.assertEqual(set(self.root.rglob("*")), before)
            self.assertEqual(list(outside.iterdir()), [])

    def test_workflow_destination_symlink(self) -> None:
        """Never write through a link in place of the workflow folder."""
        self.project.mkdir()
        workflow = self.project / "workflow"
        outside = self.root / "outside workflow"
        outside.mkdir()
        self.make_symlink(workflow, outside, directory=True)
        for flags in ((), ("--apply",)):
            result = self.run_init(*flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"Symlink is not allowed: {workflow}", result.stderr)
            self.assertEqual(set(self.project.rglob("*")), {workflow})
            self.assertEqual(list(outside.iterdir()), [])

    def test_symlink_project_and_ancestor(self) -> None:
        """Reject a linked project root and paths descending through links."""
        outside = self.root / "outside"
        outside.mkdir()
        self.make_symlink(self.project, outside, directory=True)
        for target in (
            self.project,
            self.project / "nested",
            self.project / ".." / "other",
        ):
            with self.subTest(target=target):
                result = self.run_init("--apply", project=target)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Symlink is not allowed", result.stderr)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse((self.root / "other").exists())

    def test_inside_kit_targets(self) -> None:
        """Reject the kit root and its existing or future descendants."""
        before = set(self.kit.rglob("*"))
        for target in (
            self.kit,
            self.kit / "new project",
            self.kit / "scripts" / ".." / "new project",
        ):
            with self.subTest(target=target):
                result = self.run_init("--apply", project=target)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("outside the kit", result.stderr)
        self.assertEqual(set(self.kit.rglob("*")), before)

    def test_selected_destination_inside_kit(self) -> None:
        """Reject overlapping destinations when the kit is named workflow."""
        renamed = self.root / "workflow"
        self.kit.rename(renamed)
        self.kit = renamed
        result = self.run_init("--templates", "--apply", project=self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside the kit", result.stderr)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.kit / "README.md").exists())

    def load_main(self) -> Callable[[Sequence[str]], int]:
        """Load the extracted script for deterministic fault injection.

        Returns:
            The extracted main function accepting command-line arguments.
        """
        return cast(
            Callable[[Sequence[str]], int],
            runpy.run_path(str(self.kit / "scripts/init.py"))["main"],
        )

    def test_missing_kit_directory(self) -> None:
        """Report a kit removed after the script was loaded."""
        main = self.load_main()
        self.kit.rename(self.root / "moved kit")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            result = main([str(self.project), "--apply"])
        self.assertEqual(result, 1)
        self.assertEqual(
            err.getvalue(), f"Error: Missing kit directory: {self.kit}\n"
        )
        self.assertFalse(self.project.exists())

    def test_preflight_lstat_error(self) -> None:
        """Reject inaccessible selected paths before writing."""
        main = self.load_main()
        real_lstat = pathlib.Path.lstat
        self.project.mkdir()
        for failed in (
            self.kit / "LICENSE",
            self.project / "LICENSE.workflow-kit",
        ):
            with self.subTest(path=failed):

                def failing_lstat(
                    path: pathlib.Path, blocked: pathlib.Path = failed
                ) -> os.stat_result:
                    if path == blocked:
                        raise PermissionError("Injected lstat failure")
                    return real_lstat(path)

                out, err = io.StringIO(), io.StringIO()
                with (
                    mock.patch.object(pathlib.Path, "lstat", failing_lstat),
                    contextlib.redirect_stdout(out),
                    contextlib.redirect_stderr(err),
                ):
                    result = main([str(self.project), "--apply"])
                self.assertNotEqual(result, 0)
                self.assertIn("Injected lstat failure", err.getvalue())
                self.assertEqual(list(self.project.iterdir()), [])

    def test_preflight_stat_error(self) -> None:
        """An inaccessible path during the alias check blocks application."""
        main = self.load_main()
        real_stat = pathlib.Path.stat
        self.project.mkdir()

        def failing_stat(
            path: pathlib.Path, *, follow_symlinks: bool = True
        ) -> os.stat_result:
            if path == self.project:
                raise PermissionError("Injected stat failure")
            return real_stat(path, follow_symlinks=follow_symlinks)

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(pathlib.Path, "stat", failing_stat),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            result = main([str(self.project), "--apply"])
        self.assertNotEqual(result, 0)
        self.assertIn("Injected stat failure", err.getvalue())
        self.assertEqual(list(self.project.iterdir()), [])

    def test_destination_occupied_before_creation(self) -> None:
        """Recheck a destination occupied between preflight and application."""
        apply = cast(
            Callable[[Sequence[tuple[pathlib.Path, bytes]]], int],
            runpy.run_path(str(self.kit / "scripts/init.py"))[
                "apply_additions"
            ],
        )
        self.project.mkdir()
        first = self.project / "AGENTS.md"
        raced = self.project / "LICENSE.workflow-kit"
        raced.write_bytes(b"Concurrent addition")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = apply([(first, b"Guide"), (raced, b"License")])
        self.assertEqual(result, 1)
        self.assertEqual(raced.read_bytes(), b"Concurrent addition")
        self.assertEqual(out.getvalue(), f"Added: {first}\n")
        self.assertIn(
            f"Application stopped: Destination appeared: {raced}",
            err.getvalue(),
        )

    def test_file_appearing_during_application(self) -> None:
        """Exclusive creation preserves a file appearing after all checks."""
        main = self.load_main()
        real_open = pathlib.Path.open
        raced = self.project / "LICENSE.workflow-kit"

        def racing_open(
            path: pathlib.Path, mode: Literal["rb", "xb"], buffering: int = -1
        ) -> BinaryIO:
            if path == raced and mode == "xb":
                with real_open(path, "wb") as file:
                    file.write(b"Concurrent addition")
            return real_open(path, mode, buffering)

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(pathlib.Path, "open", racing_open),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            result = main([str(self.project), "--templates", "--apply"])
        self.assertNotEqual(result, 0)
        self.assertEqual(raced.read_bytes(), b"Concurrent addition")
        self.assertIn(f"Added: {self.project / 'AGENTS.md'}", out.getvalue())
        self.assertNotIn(f"Added: {raced}", out.getvalue())
        self.assertIn("Application stopped", err.getvalue())
        self.assertFalse((self.project / "workflow/templates").exists())

    def test_partial_write_failure(self) -> None:
        """Report a created file that may contain incomplete bytes."""
        main = self.load_main()
        real_open = pathlib.Path.open
        guide = "workflow/review.md"
        failed = self.project / guide

        @contextlib.contextmanager
        def partial_file() -> Iterator[BinaryIO]:
            with real_open(failed, "xb") as file:
                real_write = file.write

                def fail_write(contents: bytes) -> int:
                    real_write(contents[:1])
                    raise OSError("Injected partial write")

                with mock.patch.object(file, "write", side_effect=fail_write):
                    yield file

        def partial_open(
            path: pathlib.Path, mode: Literal["rb", "xb"], buffering: int = -1
        ) -> contextlib.AbstractContextManager[BinaryIO]:
            if path == failed and mode == "xb":
                return partial_file()
            return real_open(path, mode, buffering)

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(pathlib.Path, "open", partial_open),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            result = main([str(self.project), "--templates", "--apply"])
        self.assertNotEqual(result, 0)
        self.assertEqual(
            failed.read_bytes(), (self.kit / guide).read_bytes()[:1]
        )
        self.assertIn(f"Added: {self.project / 'AGENTS.md'}", out.getvalue())
        self.assertIn(
            f"Added: {self.project / 'workflow/README.md'}", out.getvalue()
        )
        self.assertIn(f"Added (may be incomplete): {failed}", out.getvalue())
        self.assertIn("Injected partial write", err.getvalue())
        self.assertFalse((self.project / "workflow/verification.md").exists())
        self.assertFalse((self.project / "workflow/templates").exists())

    def test_io_failure_after_first_addition(self) -> None:
        """Stop after an I/O failure and report files already written."""
        main = self.load_main()
        real_open = pathlib.Path.open
        failed = self.project / "LICENSE.workflow-kit"

        def failing_open(
            path: pathlib.Path, mode: Literal["rb", "xb"], buffering: int = -1
        ) -> BinaryIO:
            if path == failed and mode == "xb":
                raise OSError("Injected write failure")
            return real_open(path, mode, buffering)

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(pathlib.Path, "open", failing_open),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            result = main([str(self.project), "--templates", "--apply"])
        self.assertNotEqual(result, 0)
        self.assertEqual(
            (self.project / "AGENTS.md").read_bytes(),
            (self.kit / "AGENTS.md").read_bytes(),
        )
        self.assertIn(f"Added: {self.project / 'AGENTS.md'}", out.getvalue())
        self.assertIn("Injected write failure", err.getvalue())
        self.assertFalse(failed.exists())
        self.assertFalse((self.project / "workflow/templates").exists())


if __name__ == "__main__":
    unittest.main()

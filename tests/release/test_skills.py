"""Check skill invocation settings and the shared pause record folder."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
# The release workflow runs these tests without installing the package.
sys.path.insert(0, str(ROOT / "src"))

from workflow_kit.manager import skills

SKILLS = ROOT / "skills"
SKILL_NAMES = (
    "drive-to-completion",
    "pause-work",
    "prepare-release",
    "resume-work",
    "review-artifact",
    "review-overview",
    "share-progress",
    "write-docs-and-issues",
)
SELF_STARTING = "write-docs-and-issues"
RECORDS = "${XDG_STATE_HOME:-$HOME/.local/state}/workflow-kit-records/"


class SkillInvocationTest(unittest.TestCase):
    """Check which skills each host may start implicitly."""

    def test_skill_directories(self) -> None:
        """Exactly the named skills are shipped."""
        self.assertCountEqual(
            [path.name for path in SKILLS.iterdir()], SKILL_NAMES
        )

    def test_claude_invocation(self) -> None:
        """Claude Code can start only the writing skill on its own."""
        for name in SKILL_NAMES:
            with self.subTest(skill=name):
                text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
                start, frontmatter, _ = text.split("---\n", 2)
                self.assertEqual(start, "")
                # Match whole lines so this check needs no YAML parser.
                lines = frontmatter.splitlines()
                self.assertIn(f"name: {name}", lines)
                if name == SELF_STARTING:
                    self.assertNotIn("disable-model-invocation", frontmatter)
                else:
                    self.assertIn("disable-model-invocation: true", lines)

    def test_no_commands_on_load(self) -> None:
        """Claude Code runs no shell command while loading a skill."""
        for path in SKILLS.rglob("*.md"):
            with self.subTest(file=path.relative_to(SKILLS).as_posix()):
                self.assertFalse(skills.runs_on_load(path.read_bytes()))

    def test_codex_invocation(self) -> None:
        """Codex can select only the writing skill implicitly."""
        for name in SKILL_NAMES:
            with self.subTest(skill=name):
                metadata = SKILLS / name / "agents/openai.yaml"
                implicit = "true" if name == SELF_STARTING else "false"
                self.assertEqual(
                    metadata.read_text(encoding="utf-8").splitlines(),
                    ["policy:", f"  allow_implicit_invocation: {implicit}"],
                )


class PausedWorkTest(unittest.TestCase):
    """Check that resuming looks where pausing saves."""

    def test_shared_record(self) -> None:
        """Both skills name the same folder, file, status and search lines."""
        for name in ("pause-work", "resume-work"):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            for expected in (
                RECORDS,
                "`paused.md`",
                "Status: Paused",
                "- Status:",
                "- Project:",
            ):
                with self.subTest(skill=name, expected=expected):
                    self.assertIn(expected, text)

    def test_record_section_count(self) -> None:
        """The count that pausing checks matches its record template."""
        text = (SKILLS / "pause-work/SKILL.md").read_text(encoding="utf-8")
        template = text.split("```markdown\n", 1)[1].split("```", 1)[0]
        sections = template.count("\n## ")
        self.assertRegex(
            text,
            r"paused\.md`\s+in\s+its\s+own\s+call\.\s+"
            rf"It\s+must\s+print\s+at\s+least\s+{sections}\.",
        )

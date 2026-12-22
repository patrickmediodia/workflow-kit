"""Check Claude Code role settings and procedure references."""

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENTS = ROOT / "adapters/claude/agents"
# Kept separate from the role source to catch unintended changes there.
ROLE_SETTINGS = {
    "planner": ("claude-opus-5-6", "medium", "docs/workflow/planning.md"),
    "implementer": (
        "claude-sonnet-5-6",
        "medium",
        "docs/workflow/implementation.md",
    ),
    "verifier": (
        "claude-sonnet-5-6",
        "medium",
        "docs/workflow/verification.md",
    ),
    "reviewer": ("claude-sonnet-5-6", "high", "docs/workflow/review.md"),
    "synthesizer": ("claude-opus-5-6", "medium", "docs/workflow/review.md"),
    "classifier": ("claude-sonnet-5-6", "low", "docs/workflow/risk.md"),
    "artifact-writer": (
        "claude-sonnet-5-6",
        "medium",
        "docs/workflow/artifacts.md",
    ),
    "publisher": ("claude-sonnet-5-6", "low", "docs/workflow/publication.md"),
}
WORKFLOW_INDEX = "docs/workflow.md"


class ClaudeAdapterTest(unittest.TestCase):
    """Check the shipped agent definitions against the role routing."""

    def test_role_files(self) -> None:
        """Exactly the named role files are shipped."""
        self.assertCountEqual(
            [path.name for path in AGENTS.iterdir()],
            [f"{role}.md" for role in ROLE_SETTINGS],
        )

    def test_role_definitions(self) -> None:
        """Every role has the approved settings and procedure references."""
        for role, (model, effort, procedure) in ROLE_SETTINGS.items():
            with self.subTest(role=role):
                agent_path = AGENTS / f"{role}.md"
                self.assertFalse(agent_path.is_symlink())
                start, frontmatter, instructions = agent_path.read_text(
                    encoding="utf-8"
                ).split("---\n", 2)
                self.assertEqual(start, "")
                # Each generated line is a plain key and a JSON string, so
                # this check needs no YAML parser.
                fields = [
                    line.split(": ", 1) for line in frontmatter.splitlines()
                ]
                self.assertEqual(
                    [key for key, _ in fields],
                    ["name", "description", "model", "effort"],
                )
                agent = {key: json.loads(value) for key, value in fields}
                self.assertEqual(agent["name"], role)
                self.assertEqual(agent["model"], model)
                self.assertEqual(agent["effort"], effort)
                self.assertIsInstance(agent["description"], str)
                self.assertTrue(agent["description"].strip())
                references = set(
                    re.findall(
                        r"(?<![\w/])docs/workflow(?:/[\w-]+)?\.md\b"
                        r"(?![/-]|\.\w)",
                        instructions,
                    )
                )
                self.assertIn(WORKFLOW_INDEX, references)
                self.assertIn(procedure, references)
                for reference in references:
                    self.assertTrue((ROOT / reference).is_file(), reference)

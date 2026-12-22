"""Check Codex role settings and shared workflow procedure references."""

import pathlib
import re
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENTS = ROOT / "adapters/codex/agents"
ROLE_SETTINGS = {
    "planner": ("gpt-6.3-astra", "medium", "docs/workflow/planning.md"),
    "implementer": (
        "gpt-6.2-sol",
        "medium",
        "docs/workflow/implementation.md",
    ),
    "verifier": ("gpt-6.2-sol", "medium", "docs/workflow/verification.md"),
    "reviewer": ("gpt-6.2-sol", "high", "docs/workflow/review.md"),
    "synthesizer": ("gpt-6.3-astra", "medium", "docs/workflow/review.md"),
    "classifier": ("gpt-6.2-sol", "low", "docs/workflow/risk.md"),
    "artifact-writer": ("gpt-6.2-sol", "medium", "docs/workflow/artifacts.md"),
    "publisher": ("gpt-6.2-sol", "low", "docs/workflow/publication.md"),
}
WORKFLOW_INDEX = "docs/workflow.md"


class CodexAdapterTest(unittest.TestCase):
    """Check the shipped agent definitions against the role routing."""

    def test_role_files(self) -> None:
        """Exactly the named standalone role files are shipped."""
        self.assertCountEqual(
            [path.name for path in AGENTS.iterdir()],
            [f"{role}.toml" for role in ROLE_SETTINGS],
        )

    def test_role_definitions(self) -> None:
        """Every role has the approved settings and procedure references."""
        for role, (model, effort, procedure) in ROLE_SETTINGS.items():
            with self.subTest(role=role):
                agent_path = AGENTS / f"{role}.toml"
                self.assertFalse(agent_path.is_symlink())
                with agent_path.open("rb") as agent_file:
                    agent = tomllib.load(agent_file)
                self.assertEqual(
                    set(agent),
                    {
                        "name",
                        "description",
                        "model",
                        "model_reasoning_effort",
                        "developer_instructions",
                    },
                )
                self.assertEqual(agent["name"], role)
                self.assertEqual(agent["model"], model)
                self.assertEqual(agent["model_reasoning_effort"], effort)
                self.assertIsInstance(agent["description"], str)
                self.assertTrue(agent["description"].strip())
                instructions = agent["developer_instructions"]
                self.assertIsInstance(instructions, str)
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

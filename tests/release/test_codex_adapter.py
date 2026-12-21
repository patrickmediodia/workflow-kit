"""Check that the Codex roles refer to their shared workflow procedures."""

import pathlib
import re
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
ROLE_PROCEDURES = {
    "planner": "docs/workflow/planning.md",
    "implementer": "docs/workflow/implementation.md",
    "reviewer": "docs/workflow/review.md",
}
WORKFLOW_INDEX = "docs/workflow.md"


class CodexAdapterTest(unittest.TestCase):
    """Check the shipped agent definitions against the role routing."""

    def test_role_procedure_references(self) -> None:
        """Every role directly references its procedure and the index."""
        for role, procedure in ROLE_PROCEDURES.items():
            with self.subTest(role=role):
                agent_path = ROOT / "adapters/codex/agents" / f"{role}.toml"
                with agent_path.open("rb") as agent_file:
                    agent = tomllib.load(agent_file)
                self.assertEqual(agent["name"], role)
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

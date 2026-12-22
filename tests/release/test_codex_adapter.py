"""Check Codex role settings, procedure references and project read rules."""

import ast
import pathlib
import re
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENTS = ROOT / "adapters/codex/agents"
GITHUB_READ_RULES = ROOT / ".codex/rules/workflow-kit-github-reads.rules"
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

    def test_github_read_rules(self) -> None:
        """Only the approved GitHub read prefixes may have an allow rule."""
        # The shipped Starlark configuration uses only literal prefix_rule
        # calls. Verify this restricted syntax without executing the source.
        statements = ast.parse(GITHUB_READ_RULES.read_text(encoding="utf-8"))
        prefixes = []
        for statement in statements.body:
            assert isinstance(statement, ast.Expr)
            call = statement.value
            assert isinstance(call, ast.Call)
            assert isinstance(call.func, ast.Name)
            self.assertEqual(call.func.id, "prefix_rule")
            self.assertEqual(call.args, [])
            settings = {
                keyword.arg: ast.literal_eval(keyword.value)
                for keyword in call.keywords
            }
            self.assertEqual(len(settings), len(call.keywords))
            self.assertEqual(
                set(settings), {"pattern", "decision", "match", "not_match"}
            )
            self.assertEqual(settings["decision"], "allow")
            self.assertTrue(settings["match"])
            self.assertTrue(settings["not_match"])
            prefixes.append(settings["pattern"])
        self.assertCountEqual(
            prefixes,
            [
                ["gh", "issue", "view"],
                ["gh", "issue", "list"],
                ["gh", "pr", "view"],
                ["gh", "pr", "list"],
                ["gh", "pr", "checks"],
                ["gh", "pr", "diff"],
                ["gh", "repo", "view"],
                ["gh", "run", "view"],
                ["gh", "run", "list"],
                ["gh", "release", "list"],
                ["gh", "release", "view"],
                ["gh", "label", "list"],
                ["gh", "workflow", "list"],
                ["gh", "issue", "status"],
                ["gh", "pr", "status"],
                ["gh", "repo", "list"],
                ["gh", "run", "watch"],
                ["gh", "workflow", "view"],
                ["gh", "search", "issues"],
                ["gh", "search", "prs"],
                ["gh", "search", "commits"],
                ["gh", "search", "code"],
                ["gh", "search", "repos"],
            ],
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

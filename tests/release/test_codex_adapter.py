"""Check the Codex project read rules."""

import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GITHUB_READ_RULES = ROOT / ".codex/rules/workflow-kit-github-reads.rules"


class CodexAdapterTest(unittest.TestCase):
    """Check the shipped Codex configuration."""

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

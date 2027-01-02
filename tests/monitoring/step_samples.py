"""Made-up runs with every state, saved by the real commands."""

from collections.abc import Sequence
import pathlib

from tests import monitor_support
from workflow_kit.tracking.persistence import storage
from workflow_kit.tracking.reporting import cli

CHECKOUT = "Let guests check out"
SEARCH = "Make search faster"
HELP = "Translate the help pages"
RUNS = ("checkout", "search", "help")
RECORD = "https://example.com/record/marker-record"


class _Run:
    """Save the tasks of one made-up run."""

    def __init__(
        self, store: storage.StateStore, name: str, title: str
    ) -> None:
        self._store = store
        self._name = name
        self._title = title
        self._command = "create"

    def run(self, command: str, task: str, *options: str) -> None:
        """Run a command about one task, which must succeed."""
        arguments = [*command.split(), "--run", self._name, "--task", task]
        status = cli.main(
            ["--root", str(self._store.root), *arguments, *options]
        )
        assert status == 0, (command, task)

    def add(self, task: str, title: str, *options: str) -> None:
        """Create the run with its first task, or add another one."""
        self.run(
            self._command,
            task,
            "--parent=work",
            f"--parent-title={self._title}",
            f"--title={title}",
            "--owner=made-up-owner",
            *options,
        )
        self._command = "add"

    def finish(self, task: str, summary: str) -> None:
        """Start a task and record its Completed handoff."""
        self.run("record start", task)
        self.run(
            "record handoff",
            task,
            "--outcome=Completed",
            f"--summary={summary}",
            "--evidence=made up",
        )

    def accept(self, task: str, *options: str) -> None:
        """Accept a finished task."""
        self.run(
            "accept", task, "--update=2", "--covers=marker-covers", *options
        )

    def ask(self, task: str, covers: str, *options: str) -> None:
        """Ask for an approval."""
        self.run(
            "request",
            task,
            f"--covers={covers}",
            f"--record={RECORD}",
            *options,
        )

    def answer(self, task: str, said: str, *options: str) -> None:
        """Save an answer."""
        self.run("answer", task, said, f"--record={RECORD}", *options)


def _planned_work(run: _Run) -> None:
    run.add("plan", "Plan guest checkout")
    run.finish("plan", "Two parts. The payment provider stays the same.")
    run.accept("plan", "--note=marker-note")
    run.add(
        "approve-plan",
        "Approve the plan",
        "--kind=approval",
        "--depends-on=plan",
    )
    run.ask("approve-plan", "The issue draft and Change 1.")
    run.answer("approve-plan", "approved", "--by=human")


def _approvals(run: _Run) -> None:
    run.add("ticket", "Approve the ticket plan", "--kind=approval")
    run.answer(
        "ticket",
        "approved",
        "--by=orchestrator",
        "--covers=The ticket plan of the address form.",
    )
    run.add("pilot", "Approve the pilot in one store", "--kind=approval")
    run.ask("pilot", "The pilot in Oslo, before its checks finish.", "--early")
    run.answer("pilot", "approved", "--by=human")
    run.add("wallet", "Approve paying with a wallet", "--kind=approval")
    run.ask("wallet", "The wallet option.")
    run.answer("wallet", "declined", "--by=human")
    run.add("card", "Approve a loyalty card", "--kind=approval")
    run.ask("card", "The loyalty card.")
    run.run("cancel", "card", f"--record={RECORD}")
    run.add("release", "Approve the release to one store", "--kind=approval")
    run.ask(
        "release",
        "Commit 5a80c21 for the store in Oslo only. Checks passed and the "
        "review has no open findings.",
    )


def _work(run: _Run) -> None:
    run.add("receipts", "Send receipts to guests by email")
    run.finish("receipts", "Receipts arrive within a minute.")
    run.add("reader", "Check the journey with a screen reader")
    run.run("record start", "reader")
    run.run(
        "record progress",
        "reader",
        "--summary=The basket is done. Payment is next.",
    )
    run.add("copy", "Agree on the words of the payment page")
    run.run("record start", "copy")
    run.run(
        "record block",
        "copy",
        "--summary=Two wordings are ready.",
        "--blocker=Which wording should the button have?",
    )
    run.add("note", "Write the release note", "--depends-on=plan")
    run.add("ship", "Release guest checkout to one store", "--depends-on=note")
    run.add("gift", "Sell gift cards to guests")
    run.run("cancel", "gift", f"--record={RECORD}")


def _reviews(run: _Run) -> None:
    for task, title, verdict, summary in (
        ("payment", "Review the payment step", "approved", "No open findings."),
        (
            "results",
            "Review the results page",
            "changes requested",
            "Escape closes the whole page. That must be fixed before release.",
        ),
        ("speed", "Review the speed test", "blocked", "No test data."),
        ("words", "Review the accented words", "pending", "Half is checked."),
    ):
        run.add(task, title, "--kind=review")
        run.finish(task, summary)
        run.accept(task, f"--verdict={verdict}")


def _outdated(run: _Run) -> None:
    run.add("index", "Build the index for products")
    run.finish("index", "Words with accents are found.")
    run.accept("index")
    run.add("size", "Measure the size of the index", "--depends-on=index")
    run.finish("size", "It fits in memory.")
    run.accept("size")
    run.add(
        "launch",
        "Approve the new results page",
        "--kind=approval",
        "--depends-on=index",
    )
    run.ask("launch", "Commit 0b7d9e4 of the results page.")
    run.answer("launch", "approved", "--by=human")
    run.run("retry", "index")
    run.run("record start", "index")
    run.run("record progress", "index", "--summary=Fixing words with accents.")


def _plain(run: _Run) -> None:
    run.add("choose", "Choose the articles to translate first")
    run.finish("choose", "Twenty articles cover most visits.")
    run.add("translate", "Translate the first ten articles")
    run.run("record start", "translate")
    run.add("publish", "Publish the translated articles")


def save(root: pathlib.Path) -> Sequence[str]:
    """Save the made-up runs through a writer of their own.

    Returns:
        The name of each run, in the order to show them.
    """
    store = storage.StateStore(root)
    checkout, search, plain = (
        _Run(store, name, title)
        for name, title in zip(RUNS, (CHECKOUT, SEARCH, HELP), strict=True)
    )
    with monitor_support.server(store):
        for part in (_planned_work, _approvals, _work):
            part(checkout)
        _outdated(search)
        _reviews(search)
        _plain(plain)
    return RUNS

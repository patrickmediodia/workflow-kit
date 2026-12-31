"""Made-up runs that cover every state the page shows."""

import pathlib

from tests.monitoring.web import support
from workflow_kit.tracking.state import models

_DONE = models.Handoff.COMPLETED
_HANDOFF = models.Event.HANDOFF
CHECKOUT = "Rebuild checkout so guests can pay"
BACKUPS = "Move nightly backups"
HELP = "Translate the help center"

_RUNS = {
    "checkout": (
        CHECKOUT,
        (
            support.Task(
                "Remove the sign-in wall", _HANDOFF, _DONE, 70, "The wall went."
            ),
            support.Task(
                "Store the basket", _HANDOFF, _DONE, 120, "Baskets last."
            ),
            support.Task(
                "Build the payment step",
                models.Event.START,
                minutes_ago=8,
                summary="Card payments work.",
            ),
            support.Task(
                "Design the address form",
                _HANDOFF,
                models.Handoff.NEEDS_DECISION,
                12,
                "Both forms pass the tests.",
                ("Postcode first?",),
            ),
            support.Task("Write the release note"),
        ),
    ),
    "backups": (
        BACKUPS,
        (
            support.Task(
                "Restore last night’s backup",
                models.Event.BLOCK,
                minutes_ago=34,
                summary="The restore stopped.",
                blockers=("Read access", "A test database", "A time slot"),
            ),
            support.Task(
                "Compare the size of backups",
                models.Event.EARLY_EXIT,
                minutes_ago=52,
                summary="Sizes match for 60 days.",
            ),
            support.Task(
                "Copy the old backups",
                _HANDOFF,
                models.Handoff.BLOCKED,
                90,
                "The copy did not start.",
                ("No free space",),
            ),
        ),
    ),
    "help": (
        HELP,
        (
            support.Task("Choose the articles"),
            support.Task("Set up the two languages"),
        ),
    ),
}


def save(
    root: pathlib.Path, *, first: tuple[support.Task, ...] = ()
) -> tuple[str, ...]:
    """Save the made-up runs.

    Args:
        root: The state root to save them in.
        first: Tasks to add at the start of each run.

    Returns:
        The name of each run, in the order to show them.
    """
    for run_id, (title, tasks) in _RUNS.items():
        support.save_run(root, run_id, title, first + tasks)
    return tuple(_RUNS)

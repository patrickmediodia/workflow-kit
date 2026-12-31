"""Names of runs and tasks as every view of the monitor shows them."""

from workflow_kit.monitoring import backend


def title_label(title: str) -> str:
    """Put a title on a single line.

    Returns:
        The title with each run of whitespace as one space.
    """
    # Titles may contain Unicode whitespace, including line separators.
    # Keep table rows and aligned detail fields on a single logical line.
    return " ".join(title.split())


def run_name(run: backend.RunSnapshot) -> str:
    """Name a run after its parents.

    Returns:
        The first parent's title and how many more there are.
    """
    name = title_label(run.parents[0].title)
    additional = len(run.parents) - 1
    return f"{name} + {additional} more" if additional else name

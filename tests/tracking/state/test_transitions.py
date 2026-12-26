"""Validate manifest update rules, their messages and their order."""

from collections.abc import Callable
import dataclasses
import functools

import pytest

from tests.tracking.state import fixtures
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import transitions

_FIRST = fixtures.ASSIGNMENT
_SECOND = models.Assignment("task2", "Task two", fixtures.ATTEMPT2, 1, "worker")
_ONE = models.Parent("parent1", "Parent one", (_FIRST,))
_TWO = models.Parent("parent2", "Parent two", (_SECOND,))
_PREVIOUS = models.Manifest("run1", 2, (_ONE, _TWO))

type _Change = Callable[[], models.Manifest]


def _update(
    *parents: models.Parent, run_id: str = "run1", revision: int = 3
) -> models.Manifest:
    return models.Manifest(run_id, revision, parents or (_ONE, _TWO))


def _parent(
    parent: models.Parent, *tasks: models.Assignment, title: str = ""
) -> models.Parent:
    return dataclasses.replace(
        parent, title=title or parent.title, tasks=tasks or parent.tasks
    )


_task = functools.partial(dataclasses.replace, _FIRST)


_RUN = "Manifest run ID cannot change"
_REVISION = "Manifest revision must increase"
_REMOVED_PARENT = "Manifest cannot remove existing parents"
_PARENT_TITLE = "Parent title cannot change"
_PARENT_ORDER = "Existing parent order cannot change"
_REMOVED_TASK = "Manifest cannot remove existing tasks"
_TASK_ORDER = "Existing task order cannot change"
_TASK_PARENT = "Task parent cannot change"
_TASK_TITLE = "Task title cannot change"
_HIGHER = "Changed task requires a higher revision"
_NEW_ID = "Changed task requires a new assignment ID"


@pytest.mark.parametrize(
    ("message", "change"),
    [
        # One broken rule each.
        (_RUN, lambda: _update(run_id="other")),
        (_REVISION, lambda: _update(revision=2)),
        (_REVISION, lambda: _update(revision=1)),
        (_REMOVED_PARENT, lambda: _update(_ONE)),
        (_REMOVED_PARENT, lambda: _update(_TWO)),
        (_PARENT_TITLE, lambda: _update(_ONE, _parent(_TWO, title="New"))),
        (_PARENT_ORDER, lambda: _update(_TWO, _ONE)),
        (
            _REMOVED_TASK,
            lambda: _update(
                _parent(_ONE, _task(task_id="task3")),
                _TWO,
            ),
        ),
        (
            _TASK_ORDER,
            lambda: _update(
                _parent(_ONE, _SECOND),
                _parent(_TWO, _FIRST),
            ),
        ),
        (
            _TASK_PARENT,
            lambda: _update(
                _parent(_ONE, _FIRST, _SECOND),
                models.Parent(
                    "parent2",
                    "Parent two",
                    (dataclasses.replace(_SECOND, task_id="task3"),),
                ),
            ),
        ),
        (
            _TASK_TITLE,
            lambda: _update(_parent(_ONE, _task(title="New")), _TWO),
        ),
        (
            _HIGHER,
            lambda: _update(_parent(_ONE, _task(owner="other")), _TWO),
        ),
        (
            _NEW_ID,
            lambda: _update(_parent(_ONE, _task(revision=2)), _TWO),
        ),
        # A new task cannot take over an existing attempt ID.
        (
            _NEW_ID,
            lambda: _update(
                _parent(_ONE, _FIRST, _task(task_id="task3")),
                _TWO,
            ),
        ),
        # Two broken rules: the earlier check reports.
        (_RUN, lambda: _update(run_id="other", revision=2)),
        (_REVISION, lambda: _update(_ONE, revision=2)),
        (_REMOVED_PARENT, lambda: _update(_parent(_TWO, title="New"))),
        (_PARENT_TITLE, lambda: _update(_parent(_TWO, title="New"), _ONE)),
        (_PARENT_TITLE, lambda: _update(_parent(_ONE, title="New"))),
        (_PARENT_ORDER, lambda: _update(_TWO, _parent(_ONE, _SECOND))),
        (
            _REMOVED_TASK,
            lambda: _update(
                _parent(_ONE, _SECOND, _task(task_id="task3")),
                _parent(_TWO, _task(task_id="task4")),
            ),
        ),
        (
            _TASK_ORDER,
            lambda: _update(
                _parent(_ONE, _SECOND),
                _parent(_TWO, _task(title="New")),
            ),
        ),
        (
            _TASK_PARENT,
            lambda: _update(
                _parent(_ONE, _FIRST, dataclasses.replace(_SECOND, title="X")),
                models.Parent(
                    "parent2", "Parent two", (_task(task_id="task3"),)
                ),
            ),
        ),
        (
            _TASK_TITLE,
            lambda: _update(_parent(_ONE, _task(title="New", owner="o")), _TWO),
        ),
        (
            _HIGHER,
            lambda: _update(
                _parent(_ONE, _task(assignment_id=fixtures.ATTEMPT3)), _TWO
            ),
        ),
        (
            _HIGHER,
            lambda: _update(
                _parent(_ONE, _task(owner="other")),
                _parent(_TWO, dataclasses.replace(_SECOND, title="New")),
            ),
        ),
        # Two broken tasks: the first task reports.
        (
            _TASK_TITLE,
            lambda: _update(
                _parent(_ONE, _task(title="New"), _SECOND),
                _parent(_TWO, _task(task_id="task3")),
            ),
        ),
        (
            _TASK_TITLE,
            lambda: _update(
                _parent(_ONE, _task(title="New")),
                _parent(_TWO, dataclasses.replace(_SECOND, owner="other")),
            ),
        ),
        (
            _NEW_ID,
            lambda: _update(
                _parent(_ONE, _task(revision=2)),
                _parent(_TWO, dataclasses.replace(_SECOND, owner="other")),
            ),
        ),
    ],
)
def test_rejected_manifest_update_names_the_first_broken_rule(
    message: str, change: _Change
) -> None:
    """Reject each forbidden change with its message, in check order."""
    with pytest.raises(models.InvalidRecordError) as error:
        transitions.check_manifest_update(_PREVIOUS, change())
    assert str(error.value) == message

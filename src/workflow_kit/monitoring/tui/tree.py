"""Group and collapse the selected run's tasks, and find renewed work."""

import dataclasses
import enum

from workflow_kit.monitoring import backend
from workflow_kit.monitoring.tui import content
from workflow_kit.tracking.state import models


class Grouping(enum.StrEnum):
    """How the task table is arranged."""

    WORK = "Work"
    WORKFLOW = "Workflow"


def parent_key(parent_id: str) -> str:
    """Make the row key of a parent's header.

    Returns:
        A key no task ID can equal.
    """
    # Colons cannot occur in validated task IDs.
    return f"parent:{parent_id}"


@dataclasses.dataclass(frozen=True)
class Selection:
    """The run and the task table row that the reader is on."""

    run_id: str | None
    row: str | None


@dataclasses.dataclass(frozen=True)
class RunIndex:
    """Locate changed identities without scanning an unchanged manifest."""

    run: backend.RunSnapshot
    tasks: dict[str, int]
    parents: dict[str, int]

    @classmethod
    def build(cls, run: backend.RunSnapshot) -> RunIndex:
        """Index a run's tasks and parents.

        Returns:
            The run with each task's and parent's position.
        """
        return cls(
            run,
            {task.task_id: i for i, task in enumerate(run.tasks)},
            {parent.parent_id: i for i, parent in enumerate(run.parents)},
        )

    def task(self, task_id: str) -> backend.TaskSnapshot | None:
        """Find a task by ID.

        Returns:
            The task, or None if the run has no such task.
        """
        position = self.tasks.get(task_id)
        return self.run.tasks[position] if position is not None else None

    def parent(self, parent_id: str) -> backend.ParentSnapshot | None:
        """Find a parent by ID.

        Returns:
            The parent, or None if the run has no such parent.
        """
        position = self.parents.get(parent_id)
        return self.run.parents[position] if position is not None else None


@dataclasses.dataclass(frozen=True)
class AttemptState:
    """Only the fields needed to recognize renewed work after recovery."""

    parent_id: str
    assignment_id: str
    revision: int
    counted_as: models.Progress | None


@dataclasses.dataclass(frozen=True)
class CollapseRecovery:
    """Remember attempts in explicitly collapsed parents of unavailable runs."""

    tasks: dict[str, AttemptState]

    def task(self, task_id: str) -> AttemptState | None:
        """Find a task by ID.

        Returns:
            The task's remembered attempt, or None.
        """
        return self.tasks.get(task_id)


@dataclasses.dataclass(frozen=True)
class Redraw:
    """What to redraw after a change to the run on screen.

    Attributes:
        index: The run now.
        parent_ids: Parents that changed or opened again.
        structural: Whether tasks or parents were added, removed or moved.
    """

    index: RunIndex
    parent_ids: set[str]
    structural: bool


class Tree:
    """Group tasks under parents, and remember each run's collapsed ones."""

    def __init__(self) -> None:
        """Start grouped by work."""
        self.grouping = Grouping.WORK
        self._collapsed: dict[str | None, dict[str, bool]] = {}
        self.groups: dict[str, content.ParentRow] = {}
        self._run_indexes: dict[str, RunIndex] = {}
        self._collapse_recovery: dict[str, CollapseRecovery] = {}

    @property
    def grouped(self) -> bool:
        """Whether tasks are shown under their parents."""
        return self.grouping == Grouping.WORK

    def cycle_grouping(self) -> None:
        """Switch to the next way of grouping."""
        modes = tuple(Grouping)
        self.grouping = modes[(modes.index(self.grouping) + 1) % len(modes)]

    def index_selected(self, run: backend.RunSnapshot) -> None:
        """Start following a run that the reader selects."""
        if run.run_id not in self._run_indexes:
            self._run_indexes[run.run_id] = RunIndex.build(run)

    def apply(
        self,
        run: backend.RunSnapshot,
        changed_tasks: set[str],
        changed_parents: set[str],
    ) -> Redraw | None:
        """Take in a changed run, opening parents whose work started again.

        Args:
            run: The run now.
            changed_tasks: Tasks that changed.
            changed_parents: Parents that changed.

        Returns:
            What to redraw if the run is on screen, or None if the run was
            not being followed.
        """
        old_index = self._run_indexes.get(run.run_id)
        if old_index is None:
            self._recover(run, changed_tasks)
            return None
        reindex = run.revision != old_index.run.revision
        index = (
            RunIndex.build(run)
            if reindex
            else dataclasses.replace(old_index, run=run)
        )
        structural = reindex and (
            index.tasks != old_index.tasks or index.parents != old_index.parents
        )
        revealed = self.reveal_renewed_work(old_index, index, changed_tasks)
        self._run_indexes[run.run_id] = index
        return Redraw(index, changed_parents | revealed, structural)

    def _recover(
        self, run: backend.RunSnapshot, changed_tasks: set[str]
    ) -> None:
        """Follow a returned run again, comparing it with what was kept."""
        recovered = self._collapse_recovery.pop(run.run_id, None)
        if recovered is not None:
            index = RunIndex.build(run)
            self.reveal_renewed_work(recovered, index, changed_tasks)
            self._run_indexes[run.run_id] = index

    def toggle(self, run_id: str | None, key: str) -> str:
        """Open or close a parent, remembering the choice.

        Args:
            run_id: The selected run.
            key: Row key of the parent's header.

        Returns:
            The parent's ID.
        """
        choices = self._collapsed.setdefault(run_id, {})
        group = self.groups[key]
        choices[key] = not group.collapsed
        return group.summary.parent_id

    def visible_rows(
        self, tasks: dict[str, backend.TaskSnapshot]
    ) -> tuple[str, ...]:
        """List the task table's rows.

        Args:
            tasks: The selected run's tasks in workflow order.

        Returns:
            Row keys of parent headers and tasks, top to bottom.
        """
        if not self.grouped:
            return tuple(tasks)
        rows: list[str] = []
        for key, group in self.groups.items():
            rows.append(key)
            if not group.collapsed:
                rows.extend(group.summary.task_ids)
        return tuple(rows)

    def remember_collapsed_attempts(self, run_id: str) -> None:
        """Forget an unavailable run, keeping what recovery needs."""
        # Release the run's full report payloads, even if it never returns.
        # Only explicitly collapsed parents need a recovery comparison.
        index = self._run_indexes.pop(run_id, None)
        choices = self._collapsed.get(run_id, {})
        if index is None or not any(choices.values()):
            return
        self._collapse_recovery[run_id] = CollapseRecovery(
            {
                task.task_id: AttemptState(
                    task.parent_id,
                    task.assignment_id,
                    task.revision,
                    task.counted_as,
                )
                for task in index.run.tasks
                if choices.get(parent_key(task.parent_id))
            }
        )

    def reveal_renewed_work(
        self,
        old: RunIndex | CollapseRecovery,
        current: RunIndex,
        task_ids: set[str],
    ) -> set[str]:
        """Forget the choice to close parents whose work started again.

        Args:
            old: The run's attempts as last seen.
            current: The run now.
            task_ids: Tasks that changed.

        Returns:
            IDs of the parents to open again.
        """
        choices = self._collapsed.get(current.run.run_id, {})
        renewed: set[str] = set()
        if not choices:
            return renewed
        # Net counts can stay the same when a retry and another report are
        # coalesced. Inspect changed leaves, including their attempt identity.
        for task_id in task_ids:
            task = current.task(task_id)
            previous_task = old.task(task_id)
            if (
                task is not None
                and choices.get(parent_key(task.parent_id))
                and task.counted_as != models.Progress.DONE
                and (
                    previous_task is None
                    or previous_task.counted_as == models.Progress.DONE
                    or previous_task.parent_id != task.parent_id
                    or previous_task.assignment_id != task.assignment_id
                    or previous_task.revision != task.revision
                    or (
                        task.counted_as == models.Progress.BLOCKED
                        and previous_task.counted_as != models.Progress.BLOCKED
                    )
                )
            ):
                renewed.add(task.parent_id)
        for parent_id in renewed:
            choices.pop(parent_key(parent_id))
        return renewed

    def group_row(
        self, parent: backend.ParentSnapshot, selection: Selection
    ) -> content.ParentRow:
        """Make a parent's header row, open or closed.

        Args:
            parent: Current summary of the parent.
            selection: Where the reader is.

        Returns:
            The header row.
        """
        choices = self._collapsed.setdefault(selection.run_id, {})
        key = parent_key(parent.parent_id)
        collapsed = choices.get(key, parent.counts.done == parent.total)
        # Retain a selected leaf on completion or when leaving Workflow.
        # A selection-driven expansion does not become a user choice.
        if selection.row in parent.task_ids:
            collapsed = False
        return content.ParentRow(parent, collapsed)

    def project(
        self,
        parents: dict[str, backend.ParentSnapshot],
        selection: Selection,
        *,
        changed: set[str],
    ) -> None:
        """Rebuild every header of the selected run.

        Args:
            parents: The selected run's parents in workflow order.
            selection: Where the reader is.
            changed: Row keys to redraw. New and changed headers are added.
        """
        previous = self.groups
        groups: dict[str, content.ParentRow] = {}
        if self.grouped:
            for parent in parents.values():
                key = parent_key(parent.parent_id)
                group = self.group_row(parent, selection)
                old = previous.get(key)
                if old is not None and old == group:
                    group = old
                else:
                    changed.add(key)
                groups[key] = group
        self.groups = groups

    def refresh(
        self,
        parent_ids: set[str],
        parents: dict[str, backend.ParentSnapshot],
        selection: Selection,
        *,
        changed: set[str],
    ) -> bool:
        """Rebuild the headers of some parents.

        Args:
            parent_ids: Parents to rebuild.
            parents: The selected run's parents.
            selection: Where the reader is.
            changed: Row keys to redraw. Changed headers are added.

        Returns:
            True if a parent opened or closed.
        """
        structure_changed = False
        if self.grouped:
            for parent_id in parent_ids:
                key = parent_key(parent_id)
                old = self.groups[key]
                group = self.group_row(parents[parent_id], selection)
                if old != group:
                    self.groups[key] = group
                    changed.add(key)
                    structure_changed |= old.collapsed != group.collapsed
        return structure_changed

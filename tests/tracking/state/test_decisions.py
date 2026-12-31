"""Check every step from every state, and what goes out of date."""

from collections.abc import Callable
import dataclasses

import pytest

from tests.tracking.state import books
from workflow_kit.tracking.reporting import named
from workflow_kit.tracking.reporting import steps
from workflow_kit.tracking.state import decisions
from workflow_kit.tracking.state import models
from workflow_kit.tracking.state import records
from workflow_kit.tracking.state import transitions

_DEP = "dep"
_TASK = "task"
_Setup = Callable[[books.Book], None]

_STEPS: dict[str, _Setup] = {
    "accept": lambda book: book.accept(_TASK),
    "request": lambda book: book.request(_TASK),
    "request early": lambda book: book.request(_TASK, early=True),
    "approve": lambda book: book.answer(_TASK),
    "approve more": lambda book: book.answer(_TASK, covers="Commit 2"),
    "decline": lambda book: book.answer(_TASK, declined=True),
    "orchestrator": lambda book: book.orchestrate(_TASK),
    "cancel": lambda book: book.cancel(_TASK),
}


def _nothing(book: books.Book) -> None:
    del book


def _checked(book: books.Book) -> None:
    book.finish(_DEP)
    book.accept(_DEP)


def _changed(book: books.Book) -> None:
    book.withdraw(_DEP)
    book.accept(_DEP)


def _then(*setups: _Setup) -> _Setup:
    def run(book: books.Book) -> None:
        for setup in setups:
            setup(book)

    return run


_DONE: _Setup = lambda book: book.finish(_TASK)
_RUN: _Setup = lambda book: book.record(_TASK, models.Event.START)
_BLOCK: _Setup = lambda book: book.finish(_TASK, models.Handoff.BLOCKED)
_ACCEPT: _Setup = lambda book: book.accept(_TASK)
_REQUEST: _Setup = lambda book: book.request(_TASK)
_EARLY: _Setup = lambda book: book.request(_TASK, early=True)
_APPROVE: _Setup = lambda book: book.answer(_TASK)
_DECLINE: _Setup = lambda book: book.answer(_TASK, declined=True)
_DELEGATE: _Setup = lambda book: book.orchestrate(_TASK)
_CANCEL: _Setup = lambda book: book.cancel(_TASK)

_WORK_STATES: list[tuple[str, _Setup, str, set[str]]] = [
    ("waiting", _nothing, "planned", {"cancel"}),
    ("ready", _checked, "ready", {"cancel"}),
    ("running", _then(_checked, _RUN), "running", {"cancel"}),
    ("blocked", _then(_checked, _BLOCK), "blocked", {"cancel"}),
    ("done too soon", _DONE, "done", {"cancel"}),
    ("done", _then(_checked, _DONE), "done", {"accept", "cancel"}),
    ("accepted", _then(_checked, _DONE, _ACCEPT), "accepted", set()),
    (
        "out of date",
        _then(_checked, _DONE, _ACCEPT, _changed),
        "out of date",
        {"accept", "cancel"},
    ),
    ("cancelled", _then(_checked, _DONE, _CANCEL), "cancelled", set()),
]
_ASK = {"request", "request early"}
_APPROVAL_STATES: list[tuple[str, _Setup, str, set[str]]] = [
    ("waiting", _nothing, "planned", {"request early", "cancel"}),
    ("ready", _checked, "ready", {*_ASK, "orchestrator", "cancel"}),
    (
        "asked",
        _then(_checked, _REQUEST),
        "waiting for approval",
        {*_ASK, "approve", "decline", "cancel"},
    ),
    (
        "asked early",
        _EARLY,
        "waiting for approval",
        {"request early", "approve", "decline", "cancel"},
    ),
    (
        "asked early, then checked",
        _then(_EARLY, _checked),
        "waiting for approval",
        {*_ASK, "approve", "decline", "cancel"},
    ),
    (
        "request out of date",
        _then(_checked, _REQUEST, _changed),
        "out of date",
        {*_ASK, "cancel"},
    ),
    ("approved", _then(_checked, _REQUEST, _APPROVE), "approved", _ASK),
    (
        "approved early",
        _then(_EARLY, _APPROVE),
        "approved early",
        {"request early", "cancel"},
    ),
    (
        "approved early, then checked",
        _then(_EARLY, _APPROVE, _checked),
        "approved early",
        {*_ASK, "approve more", "cancel"},
    ),
    (
        "early approval out of date",
        _then(_checked, _EARLY),
        "waiting for approval",
        {*_ASK, "approve", "decline", "cancel"},
    ),
    (
        "approval out of date",
        _then(_checked, _REQUEST, _APPROVE, _changed),
        "out of date",
        {*_ASK, "cancel"},
    ),
    (
        "delegated",
        _then(_checked, _DELEGATE),
        "approved by the orchestrator",
        _ASK,
    ),
    (
        "delegated, out of date",
        _then(_checked, _DELEGATE, _changed),
        "out of date",
        {*_ASK, "orchestrator", "cancel"},
    ),
    (
        "declined",
        _then(_checked, _REQUEST, _DECLINE),
        "declined",
        {*_ASK, "cancel"},
    ),
    ("cancelled", _then(_checked, _CANCEL), "cancelled", set()),
]
_MATRIX = [
    (kind, *case, step)
    for kind, cases in (
        (models.Kind.WORK, _WORK_STATES),
        (models.Kind.REVIEW, _WORK_STATES),
        (models.Kind.APPROVAL, _APPROVAL_STATES),
    )
    for case in cases
    for step in _STEPS
]


def _book(kind: models.Kind = models.Kind.WORK) -> books.Book:
    return books.Book(books.Plan(_DEP), books.Plan(_TASK, kind, (_DEP,)))


@pytest.mark.parametrize(
    "row",
    _MATRIX,
    ids=[f"{row[0]}-{row[1]}-{row[5]}" for row in _MATRIX],
)
def test_every_step_from_every_state(
    row: tuple[models.Kind, str, _Setup, str, set[str], str],
) -> None:
    """A step is saved as the table says, or refused and changes nothing."""
    kind, _, setup, state, allowed, step = row
    book = _book(kind)
    setup(book)
    assert book.state(_TASK) == state
    before = book.run
    if step in allowed:
        _STEPS[step](book)
        assert book.run != before
    else:
        with pytest.raises(models.InvalidRecordError, match="^task"):
            _STEPS[step](book)
        assert book.run == before


@pytest.mark.parametrize(
    ("verdict", "state"),
    [
        (models.Verdict.APPROVED, "accepted"),
        (models.Verdict.CHANGES_REQUESTED, "changes requested"),
        (models.Verdict.BLOCKED, "review blocked"),
        (models.Verdict.PENDING, "review pending"),
    ],
)
def test_only_an_approved_review_lets_later_work_go_ahead(
    verdict: models.Verdict, state: str
) -> None:
    """Later work waits for each other verdict."""
    book = books.Book(
        books.Plan("review", models.Kind.REVIEW),
        books.Plan("later", depends_on=("review",)),
    )
    book.finish("review")
    book.accept("review", verdict)
    assert book.state("review") == state
    goes_ahead = verdict is models.Verdict.APPROVED
    assert book.state("later") == ("ready" if goes_ahead else "planned")
    with pytest.raises(models.InvalidRecordError, match="cancel it"):
        book.cancel("review")


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"sequence": 1}, "update number"),
        ({"sequence": 3}, "update number"),
        ({"verdict": models.Verdict.APPROVED}, "takes none for work"),
        ({"relied_on": ()}, "relies on changed"),
        ({"relied_on": ((_DEP, "0" * 64),)}, "relies on changed"),
    ],
)
def test_a_wrong_acceptance_is_refused(
    changes: dict[str, object], reason: str
) -> None:
    """A raw task list cannot claim another update or other earlier work."""
    book = _book()
    _checked(book)
    book.finish(_TASK)
    before = book.run
    book.accept(_TASK)
    ((_, dep), (_, saved)) = book.run.manifest.decisions
    forged = dataclasses.replace(saved, **changes)  # type: ignore[arg-type]
    manifest = dataclasses.replace(
        book.run.manifest, decisions=((_DEP, dep), (_TASK, forged))
    )
    book.run = before
    with pytest.raises(models.InvalidRecordError, match=reason):
        book.save(manifest)


def test_a_review_needs_its_verdict_and_out_of_date_its_note() -> None:
    """Each is refused without the words that the table asks for."""
    book = _book(models.Kind.REVIEW)
    _checked(book)
    book.finish(_TASK)
    with pytest.raises(models.InvalidRecordError, match="--verdict"):
        said = steps.Said(covers="x", update=2)
        book.save(steps.accept(book.run, _TASK, said))
    book.accept(_TASK, note=None)
    _changed(book)
    with pytest.raises(models.InvalidRecordError, match="--note"):
        book.accept(_TASK, note=None)


@pytest.mark.parametrize(
    "outcome", [models.Handoff.BLOCKED, models.Handoff.NEEDS_DECISION, None]
)
def test_only_a_completed_handoff_is_accepted(
    outcome: models.Handoff | None,
) -> None:
    """No handoff and every other outcome are refused."""
    book = books.Book(books.Plan(_TASK))
    if outcome:
        book.finish(_TASK, outcome)
    with pytest.raises(models.InvalidRecordError, match="Completed handoff"):
        book.accept(_TASK)


def _chain() -> books.Book:
    book = books.Book(
        books.Plan("build"),
        books.Plan("review", models.Kind.REVIEW, ("build",)),
        books.Plan("approve", models.Kind.APPROVAL, ("review",)),
        books.Plan("publish", depends_on=("approve",)),
    )
    for name in ("build", "review"):
        book.finish(name)
        book.accept(name)
    book.request("approve")
    book.answer("approve")
    book.finish("publish")
    book.accept("publish")
    return book


@pytest.mark.parametrize(
    "change",
    [
        lambda book: book.retry("build"),
        lambda book: book.withdraw("build"),
        _then(lambda b: b.withdraw("build"), lambda b: b.accept("build")),
        lambda book: book.depend("build", "extra"),
    ],
    ids=["new attempt", "withdrawn", "accepted again", "new dependency"],
)
def test_a_change_reaches_every_later_step(change: _Setup) -> None:
    """Each later step is out of date until it is saved again."""
    book = _chain()
    book.save(
        named.added_task(book.run, named.new_task("p", "P", "extra", "E", "o"))
    )
    before = book.run
    change(book)
    for name in ("review", "approve", "publish"):
        assert book.state(name) == "out of date"
    listed = decisions.newly_out_of_date(before, book.run)
    assert listed[-3:] == ("review", "approve", "publish")


def test_it_counts_again_only_when_saved_again_in_order() -> None:
    """Each later step is accepted or asked again, one after the other."""
    book = _chain()
    book.withdraw("build")
    book.accept("build")
    with pytest.raises(models.InvalidRecordError, match="waits for approve"):
        book.accept("publish")
    with pytest.raises(models.InvalidRecordError, match="no request"):
        book.answer("approve")
    book.accept("review")
    assert book.state("approve") == "out of date"
    book.request("approve")
    book.answer("approve")
    assert book.state("publish") == "out of date"
    book.accept("publish")
    assert book.state("publish") == "accepted"


def test_an_early_approval_followed_by_a_fix() -> None:
    """The answer can be confirmed once the fixed work counts."""
    book = _book(models.Kind.APPROVAL)
    _checked(book)
    book.save(
        named.added_task(book.run, named.new_task("p", "P", "other", "O", "o"))
    )
    book.depend(_TASK, _DEP, "other")
    book.request(_TASK, early=True)
    book.answer(_TASK)
    book.retry(_DEP)
    assert book.state(_TASK) == "out of date"
    for name in (_DEP, "other"):
        book.finish(name)
        book.accept(name)
    book.answer(_TASK, covers="Commit 2")
    assert book.state(_TASK) == "approved"
    ((_, step),) = [
        item for item in book.run.manifest.decisions if item[0] == _TASK
    ]
    assert step.covers == "Commit 2"


def test_an_answer_covers_what_was_asked() -> None:
    """A new revision needs a new request."""
    book = _book(models.Kind.APPROVAL)
    _checked(book)
    book.request(_TASK)
    with pytest.raises(models.InvalidRecordError, match="Run request again"):
        book.answer(_TASK, covers="Commit 2")


@pytest.mark.parametrize(
    "change", [_nothing, _changed], ids=["current", "out of date"]
)
def test_a_full_approval_after_an_early_one_needs_covers(
    change: _Setup,
) -> None:
    """A repeated answer never turns the early approval into a full one."""
    book = _book(models.Kind.APPROVAL)
    _checked(book)
    book.request(_TASK, early=True)
    book.answer(_TASK)
    change(book)
    before = book.run
    with pytest.raises(models.InvalidRecordError, match="needs --covers"):
        book.answer(_TASK)
    assert book.run == before


def test_an_approval_by_the_orchestrator_needs_covers() -> None:
    """The message names the option that is missing."""
    book = _book(models.Kind.APPROVAL)
    _checked(book)
    with pytest.raises(models.InvalidRecordError, match="needs --covers"):
        book.answer(_TASK, by=models.Approver.ORCHESTRATOR)


def test_an_early_request_stays_early_when_nothing_waits() -> None:
    """Its answer is early too, whatever the run shows as waiting."""
    book = _book(models.Kind.APPROVAL)
    _checked(book)
    book.request(_TASK, early=True)
    book.answer(_TASK)
    assert book.state(_TASK) == "approved early"


def test_an_out_of_date_review_keeps_its_verdict() -> None:
    """Another verdict needs a new attempt."""
    book = _book(models.Kind.REVIEW)
    _checked(book)
    book.finish(_TASK)
    book.accept(_TASK, models.Verdict.CHANGES_REQUESTED)
    _changed(book)
    before = book.run
    with pytest.raises(models.InvalidRecordError, match="run retry"):
        book.accept(_TASK, models.Verdict.APPROVED)
    assert book.run == before
    book.accept(_TASK, models.Verdict.CHANGES_REQUESTED)
    assert book.state(_TASK) == "changes requested"


def test_orchestrator_cannot_answer_a_human_request() -> None:
    """Nor decline, even where nobody was asked."""
    book = _book(models.Kind.APPROVAL)
    _checked(book)
    with pytest.raises(models.InvalidRecordError, match="only answer approved"):
        book.answer(
            _TASK,
            by=models.Approver.ORCHESTRATOR,
            covers="x",
            declined=True,
        )


def test_an_approval_is_not_accepted_even_with_a_report() -> None:
    """A raw report does not turn an approval into work."""
    book = books.Book(books.Plan(_TASK, models.Kind.APPROVAL))
    ((parent, task),) = book.run.manifest.iter_tasks()
    report = models.Report(
        "run",
        parent.parent_id,
        _TASK,
        task.assignment_id,
        1,
        1,
        models.Progress.DONE,
        models.Event.HANDOFF,
        "2026-12-31T00:00:00+00:00",
        summary="Done",
        evidence=("x",),
        handoff=models.Handoff.COMPLETED,
    )
    book.run = transitions.stage_report(book.run, report)
    with pytest.raises(models.InvalidRecordError, match="Use request"):
        book.accept(_TASK)


@pytest.mark.parametrize(
    ("early", "forged"),
    [
        (True, models.Result.APPROVED),
        (False, models.Result.APPROVED_EARLY),
    ],
)
def test_an_answer_is_early_as_its_request_is(
    *, early: bool, forged: models.Result
) -> None:
    """A raw task list cannot make an early answer count, or the reverse."""
    book = _book(models.Kind.APPROVAL)
    if not early:
        _checked(book)
    book.request(_TASK, early=early)
    asked = book.run
    book.answer(_TASK)
    steps_now = dict(book.run.manifest.decisions)
    steps_now[_TASK] = dataclasses.replace(steps_now[_TASK], result=forged)
    manifest = dataclasses.replace(
        book.run.manifest, decisions=tuple(sorted(steps_now.items()))
    )
    book.run = asked
    with pytest.raises(models.InvalidRecordError, match="saved as early"):
        book.save(manifest)


def test_a_first_task_list_cannot_hold_a_step() -> None:
    """A new run follows the same rules."""
    book = books.Book(books.Plan(_TASK))
    said = steps.Said(covers="c", update=1)
    manifest = steps.accept(book.run, _TASK, said)
    with pytest.raises(models.InvalidRecordError, match="Completed handoff"):
        transitions.stage_manifest(None, manifest)


def test_a_task_without_dependencies_is_never_ready() -> None:
    """Ready needs saved dependencies that all count."""
    book = books.Book(books.Plan(_TASK))
    assert book.state(_TASK) == "planned"


def test_a_new_report_puts_an_acceptance_out_of_date() -> None:
    """What a worker does is saved, and the acceptance shows its age."""
    book = _chain()
    report = next(item for item in book.run.reports if item.task_id == "build")
    book.run = transitions.stage_report(
        book.run, dataclasses.replace(report, sequence=report.sequence + 1)
    )
    assert book.state("build") == "out of date"
    assert book.state("publish") == "out of date"


def test_a_new_attempt_drops_only_its_own_step() -> None:
    """Other saved steps and all dependencies stay."""
    book = _chain()
    book.retry("review")
    assert [name for name, _ in book.run.manifest.decisions] == [
        "approve",
        "build",
        "publish",
    ]
    assert len(book.run.manifest.dependencies) == 3


@pytest.mark.parametrize(
    ("setup", "kind", "reason"),
    [
        (_then(_checked, _DONE, _CANCEL), models.Kind.WORK, "cancelled"),
        (_then(_checked, _DONE, _ACCEPT), models.Kind.REVIEW, "add another"),
        (_then(_checked, _BLOCK), models.Kind.REVIEW, "add another"),
    ],
)
def test_new_attempts_that_are_refused(
    setup: _Setup, kind: models.Kind, reason: str
) -> None:
    """The rules refuse them, also for a raw task list."""
    book = _book()
    setup(book)
    _refuses_attempt(book, kind, reason)


def test_an_asked_approval_gets_no_new_attempt() -> None:
    """It is asked again instead."""
    book = _book(models.Kind.APPROVAL)
    _checked(book)
    book.request(_TASK)
    _refuses_attempt(book, models.Kind.APPROVAL, "Use request")


def _retried(book: books.Book) -> None:
    book.retry(_TASK)


@pytest.mark.parametrize(
    ("kind", "setup", "new"),
    [
        (models.Kind.REVIEW, _nothing, models.Kind.WORK),
        (models.Kind.REVIEW, _nothing, models.Kind.APPROVAL),
        (
            models.Kind.REVIEW,
            _then(_checked, _DONE, _retried),
            models.Kind.WORK,
        ),
        (models.Kind.APPROVAL, _nothing, models.Kind.WORK),
        (
            models.Kind.APPROVAL,
            _then(_checked, _REQUEST, _DECLINE, lambda b: b.withdraw(_TASK)),
            models.Kind.WORK,
        ),
    ],
    ids=[
        "planned review",
        "review to approval",
        "review after a retry",
        "planned approval",
        "declined, then withdrawn",
    ],
)
def test_a_review_or_an_approval_keeps_its_kind(
    kind: models.Kind, setup: _Setup, new: models.Kind
) -> None:
    """No attempt turns it into another kind."""
    book = _book(kind)
    setup(book)
    _refuses_attempt(book, new, "keep their kind")


@pytest.mark.parametrize(
    "setup",
    [_then(_checked, _DONE, _retried), _then(_checked, _BLOCK, _retried)],
    ids=["done", "blocked"],
)
def test_work_that_ever_started_keeps_its_kind(setup: _Setup) -> None:
    """A plain retry does not make it new."""
    book = _book()
    setup(book)
    _refuses_attempt(book, models.Kind.REVIEW, "add another")


def _refuses_attempt(book: books.Book, kind: models.Kind, reason: str) -> None:
    with pytest.raises(models.InvalidRecordError, match=reason):
        named.next_attempt(book.run, _TASK, "other", kind)
    manifest = book.run.manifest
    parent = manifest.parents[0]
    old = parent.tasks[1]
    task = dataclasses.replace(
        old,
        assignment_id="f617b3d3-61ef-41a2-a7c9-6ef81fa5b956",
        revision=old.revision + 1,
        kind=kind,
    )
    raw = dataclasses.replace(
        manifest,
        revision=manifest.revision + 1,
        parents=(dataclasses.replace(parent, tasks=(parent.tasks[0], task)),),
        decisions=tuple(
            item for item in manifest.decisions if item[0] != _TASK
        ),
    )
    with pytest.raises(models.InvalidRecordError, match=reason):
        book.save(raw)


def test_a_planned_task_can_change_its_kind() -> None:
    """Before it starts and has a saved step."""
    book = _book()
    book.save(named.next_attempt(book.run, _TASK, None, models.Kind.REVIEW)[0])
    assert book.kind(_TASK) is models.Kind.REVIEW


def test_an_approval_takes_no_worker_event() -> None:
    """An approval has no worker."""
    book = _book(models.Kind.APPROVAL)
    with pytest.raises(models.InvalidRecordError, match="no worker"):
        book.record(_TASK, models.Event.START)


@pytest.mark.parametrize(
    ("early", "summary"),
    [("", None), ("  ", None), ("Ran ahead", "Started early: Ran ahead. Go")],
)
def test_an_early_start_needs_a_reason(early: str, summary: str | None) -> None:
    """The reason goes into the summary."""
    book = _book()
    facts = named.Facts(summary="Go", early=early)
    if summary is None:
        with pytest.raises(models.InvalidRecordError, match="waits for dep"):
            named.next_report(book.run, _TASK, models.Event.START, facts)
    else:
        report = named.next_report(book.run, _TASK, models.Event.START, facts)
        assert report.summary == summary


def test_early_is_for_a_start_only() -> None:
    """Other events take no reason."""
    book = _book()
    book.record(_TASK, models.Event.START)
    with pytest.raises(models.InvalidRecordError, match="only with start"):
        named.next_report(
            book.run, _TASK, models.Event.BLOCK, named.Facts(early="x")
        )
    for event in (models.Event.PROGRESS, models.Event.BLOCK):
        book.record(_TASK, event)


def test_a_cancelled_task_takes_no_start() -> None:
    """Its other events are still saved."""
    book = _book()
    book.cancel(_TASK)
    with pytest.raises(models.InvalidRecordError, match="Run withdraw"):
        book.record(_TASK, models.Event.START)


def test_step_digest_covers_the_whole_step() -> None:
    """Every field changes the fingerprint."""
    step = models.Decision(
        result=models.Result.ACCEPTED,
        assignment_id="f617b3d3-61ef-41a2-a7c9-6ef81fa5b956",
        decided_at="2026-12-31T00:00:00+00:00",
        sequence=1,
        covers="a",
    )
    other = dataclasses.replace(step, relied_on=(("x", "0" * 64),))
    assert records.decision_digest(step) != records.decision_digest(other)

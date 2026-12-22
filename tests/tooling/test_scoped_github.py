"""Verify fixed GitHub actions and refusal paths without network traffic."""

import json
import subprocess
from unittest import mock

import pytest

import scripts.permissions.scoped_github

_REPO = "owner/repository"
_BRANCH = "17-test-change"
_ISSUE = 17
_PR = 23


def _pr() -> dict[str, object]:
    return {
        "id": "PR_example",
        "number": _PR,
        "state": "OPEN",
        "headRefName": _BRANCH,
        "baseRefName": "main",
        "headRepository": {"nameWithOwner": _REPO},
        "baseRepository": {"nameWithOwner": _REPO},
        "autoMergeRequest": None,
        "mergeQueueEntry": None,
        "isDraft": True,
    }


def _repository(prs: list[dict[str, object]]) -> dict[str, object]:
    return {
        "nameWithOwner": _REPO,
        "isFork": False,
        "defaultBranchRef": {"name": "main"},
        "pullRequests": {"totalCount": len(prs), "nodes": prs},
    }


def _scope(prs: list[dict[str, object]]) -> dict[str, object]:
    return {"data": {"repository": _repository(prs)}}


def _issue() -> dict[str, object]:
    return {
        "repository_url": f"https://api.github.com/repos/{_REPO}",
        "number": _ISSUE,
        "state": "open",
    }


def _run(action: str, args: list[str]) -> None:
    scripts.permissions.scoped_github.run(_REPO, _BRANCH, _ISSUE, action, args)


@pytest.mark.parametrize(
    ("action", "args", "expected"),
    [
        (
            "issue-edit",
            ["Title", "Body"],
            mock.call(
                "PATCH",
                f"repos/{_REPO}/issues/{_ISSUE}",
                {"title": "Title", "body": "Body"},
            ),
        ),
        (
            "issue-comment",
            ["@/path/to/text"],
            mock.call(
                "POST",
                f"repos/{_REPO}/issues/{_ISSUE}/comments",
                {"body": "@/path/to/text"},
            ),
        ),
        (
            "pr-edit",
            ["Title", "Body"],
            mock.call(
                "PATCH",
                f"repos/{_REPO}/pulls/{_PR}",
                {"title": "Title", "body": "Body"},
            ),
        ),
        (
            "pr-comment",
            ["--delete-last"],
            mock.call(
                "POST",
                f"repos/{_REPO}/issues/{_PR}/comments",
                {"body": "--delete-last"},
            ),
        ),
    ],
)
def test_fixed_mutations(
    action: str, args: list[str], expected: object
) -> None:
    """Only the approved issue or verified PR receives literal text."""
    with mock.patch.object(
        scripts.permissions.scoped_github,
        "_api",
        side_effect=[_scope([_pr()]), _issue(), {}],
    ) as api:
        _run(action, args)
    assert api.call_count == 3
    assert api.call_args == expected


def test_create_draft_pr() -> None:
    """Create a draft against main for the bound issue branch."""
    with mock.patch.object(
        scripts.permissions.scoped_github,
        "_api",
        side_effect=[_scope([]), _issue(), {"number": _PR}],
    ) as api:
        _run("pr-create", ["Title", "Body"])
    api.assert_called_with(
        "POST",
        f"repos/{_REPO}/pulls",
        {
            "title": "Title",
            "body": "Body",
            "head": _BRANCH,
            "base": "main",
            "draft": True,
        },
    )


def test_ready() -> None:
    """Only the verified draft ID is passed to the fixed ready mutation."""
    ready_result = {
        "data": {
            "markPullRequestReadyForReview": {
                "pullRequest": {"id": "PR_example", "isDraft": False}
            }
        }
    }
    with mock.patch.object(
        scripts.permissions.scoped_github,
        "_api",
        side_effect=[_scope([_pr()]), _issue(), ready_result],
    ) as api:
        _run("pr-ready", [])
    api.assert_called_with(
        "POST",
        "graphql",
        {
            "query": scripts.permissions.scoped_github._READY_QUERY,
            "variables": {"id": "PR_example"},
        },
    )


@pytest.mark.parametrize(
    ("action", "path"),
    [
        ("repo-read", f"repos/{_REPO}"),
        ("branch-read", f"repos/{_REPO}/branches/{_BRANCH}"),
        ("protection-read", f"repos/{_REPO}/branches/main/protection"),
        ("rulesets-read", f"repos/{_REPO}/rulesets"),
    ],
)
def test_fixed_reads(action: str, path: str) -> None:
    """Only fixed GET endpoints are queried for a bound repository."""
    with mock.patch.object(
        scripts.permissions.scoped_github,
        "_api",
        side_effect=[{"full_name": _REPO}, {}],
    ) as api:
        _run(action, [])
    if action == "repo-read":
        api.assert_called_once_with("GET", path)
    else:
        api.assert_called_with("GET", path, paginate=action == "rulesets-read")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("headRefName", "18-other-branch"),
        ("baseRefName", "integration"),
        ("headRepository", {"nameWithOwner": "other/repository"}),
        ("baseRepository", {"nameWithOwner": "other/repository"}),
        ("autoMergeRequest", {"enabledAt": "2026-12-22"}),
        ("mergeQueueEntry", {"id": "queue"}),
        ("number", True),
        ("number", 0),
        ("id", None),
        ("isDraft", "true"),
        ("state", "MERGED"),
    ],
)
def test_refuse_mismatched_pr(key: str, value: object) -> None:
    """Refuse PR mutations before any write when remote evidence is unsafe."""
    pr = _pr()
    pr[key] = value
    with mock.patch.object(
        scripts.permissions.scoped_github, "_api", return_value=_scope([pr])
    ) as api:
        with pytest.raises(ValueError):
            _run("pr-edit", ["Title", "Body"])
        assert api.call_count == 1
        with pytest.raises(ValueError):
            scripts.permissions.scoped_github.check(_REPO, _BRANCH, _ISSUE)
    assert api.call_count == 2


@pytest.mark.parametrize("key", ["autoMergeRequest", "mergeQueueEntry"])
def test_refuse_missing_auto_merge_evidence(key: str) -> None:
    """An omitted field is insufficient evidence of an inactive merge."""
    pr = _pr()
    del pr[key]
    with (
        mock.patch.object(
            scripts.permissions.scoped_github, "_api", return_value=_scope([pr])
        ) as api,
        pytest.raises(ValueError),
    ):
        scripts.permissions.scoped_github.check(_REPO, _BRANCH, _ISSUE)
    assert api.call_count == 1


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("nameWithOwner", "other/repo"),
        ("isFork", True),
        ("defaultBranchRef", {"name": "other"}),
        ("defaultBranchRef", None),
        ("pullRequests", {"totalCount": 2, "nodes": [_pr()]}),
        ("pullRequests", {"totalCount": 1, "nodes": None}),
        ("pullRequests", {"totalCount": True, "nodes": [_pr()]}),
        ("pullRequests", {"totalCount": 2, "nodes": [_pr(), _pr()]}),
    ],
)
def test_refuse_mismatched_repository(key: str, value: object) -> None:
    """Git mutations cannot proceed with a mismatched or ambiguous scope."""
    repository = _repository([_pr()])
    repository[key] = value
    with (
        mock.patch.object(
            scripts.permissions.scoped_github,
            "_api",
            return_value={"data": {"repository": repository}},
        ) as api,
        pytest.raises(ValueError),
    ):
        scripts.permissions.scoped_github.check(_REPO, _BRANCH, _ISSUE)
    assert api.call_count == 1


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("number", 99),
        ("repository_url", "https://api.github.com/repos/other/repository"),
        ("pull_request", {}),
        ("state", "closed"),
    ],
)
def test_refuse_mismatched_issue(key: str, value: object) -> None:
    """Issue and PR mutations require the bound open issue."""
    issue = _issue()
    issue[key] = value
    with (
        mock.patch.object(
            scripts.permissions.scoped_github,
            "_api",
            side_effect=[_scope([]), issue],
        ) as api,
        pytest.raises(ValueError),
    ):
        _run("issue-edit", ["Title", "Body"])
    assert api.call_count == 2


@pytest.mark.parametrize(
    ("repo", "branch", "issue", "action", "args"),
    [
        (_REPO, "main", _ISSUE, "issue-comment", ["Body"]),
        (_REPO, "18-other-branch", _ISSUE, "pr-create", ["Title", "Body"]),
        ("owner/../repo", _BRANCH, _ISSUE, "repo-read", []),
        (_REPO, _BRANCH, 0, "issue-create", ["Title", "Body"]),
        (_REPO, _BRANCH, _ISSUE, "issue-create", ["Title", "Body"]),
        (_REPO, _BRANCH, _ISSUE, "pr-merge", []),
        (_REPO, _BRANCH, _ISSUE, "branch-read", ["other"]),
        (_REPO, _BRANCH, _ISSUE, "issue-comment", ["Body", "--repo=other"]),
    ],
)
def test_refuse_unsafe_input(
    repo: str, branch: str, issue: int, action: str, args: list[str]
) -> None:
    """Invalid scope or unsupported arguments fail before any request."""
    with (
        mock.patch.object(scripts.permissions.scoped_github, "_api") as api,
        pytest.raises(ValueError),
    ):
        scripts.permissions.scoped_github.run(repo, branch, issue, action, args)
    api.assert_not_called()


def test_refuse_graphql_errors() -> None:
    """GraphQL can return partial data and errors with HTTP success."""
    response = _scope([])
    response["errors"] = [{"message": "missing permission"}]
    with (
        mock.patch.object(
            scripts.permissions.scoped_github, "_api", return_value=response
        ),
        pytest.raises(ValueError, match="GraphQL returned errors"),
    ):
        scripts.permissions.scoped_github.check(_REPO, _BRANCH, _ISSUE)


def test_no_pr_mutation_without_matching_pr() -> None:
    """Editing a PR absent from the verified scope cannot issue a write."""
    with (
        mock.patch.object(
            scripts.permissions.scoped_github,
            "_api",
            side_effect=[_scope([]), _issue()],
        ) as api,
        pytest.raises(ValueError),
    ):
        _run("pr-comment", ["Body"])
    assert api.call_count == 2


def test_no_duplicate_pr_creation() -> None:
    """An existing PR blocks creating another for the bound branch."""
    with (
        mock.patch.object(
            scripts.permissions.scoped_github,
            "_api",
            side_effect=[_scope([_pr()]), _issue()],
        ) as api,
        pytest.raises(ValueError),
    ):
        _run("pr-create", ["Title", "Body"])
    assert api.call_count == 2


def test_transport() -> None:
    """The trusted binary receives fixed parameters and JSON text via stdin."""
    result = subprocess.CompletedProcess([], 0, '{"ok": true}')
    with mock.patch.object(subprocess, "run", return_value=result) as command:
        output = scripts.permissions.scoped_github._api(
            "POST", f"repos/{_REPO}/issues/17/comments", {"body": "@file"}
        )
    assert output == {"ok": True}
    args, kwargs = command.call_args
    assert args[0] == [
        "/usr/bin/gh",
        "api",
        "--hostname",
        "github.com",
        "--method",
        "POST",
        f"repos/{_REPO}/issues/17/comments",
        "--input",
        "-",
    ]
    assert json.loads(kwargs["input"]) == {"body": "@file"}
    assert kwargs["cwd"] == "/"
    assert set(kwargs["env"]) == {
        "HOME",
        "PATH",
        "GH_CONFIG_DIR",
        "GH_HOST",
        "GH_PROMPT_DISABLED",
        "GH_NO_UPDATE_NOTIFIER",
    }
    assert kwargs["check"] is True


def test_refuse_read_redirect() -> None:
    """A renamed or mismatched repository blocks the requested endpoint."""
    with (
        mock.patch.object(
            scripts.permissions.scoped_github,
            "_api",
            return_value={"full_name": "other/repo"},
        ) as api,
        pytest.raises(ValueError),
    ):
        _run("protection-read", [])
    api.assert_called_once_with("GET", f"repos/{_REPO}")


def test_ready_requires_draft() -> None:
    """An already-ready PR does not receive another ready mutation."""
    pr = _pr()
    pr["isDraft"] = False
    with (
        mock.patch.object(
            scripts.permissions.scoped_github,
            "_api",
            side_effect=[_scope([pr]), _issue()],
        ) as api,
        pytest.raises(ValueError, match="already ready"),
    ):
        _run("pr-ready", [])
    assert api.call_count == 2


def test_check_no_open_pr() -> None:
    """The check accepts evidence of no open PR in the bound repository."""
    with mock.patch.object(
        scripts.permissions.scoped_github,
        "_api",
        side_effect=[_scope([]), _issue()],
    ) as api:
        assert (
            scripts.permissions.scoped_github.check(_REPO, _BRANCH, _ISSUE)
            is None
        )
    assert api.call_count == 2
    assert api.call_args_list[0] == mock.call(
        "POST",
        "graphql",
        {
            "query": scripts.permissions.scoped_github._SCOPE_QUERY,
            "variables": {
                "owner": "owner",
                "name": "repository",
                "head": _BRANCH,
            },
        },
    )
    api.assert_called_with("GET", f"repos/{_REPO}/issues/{_ISSUE}")


def test_remote_failure_stops_mutation() -> None:
    """A failed preflight command leaves the mutation unattempted."""
    failure = subprocess.CalledProcessError(1, ["gh", "api"])
    with (
        mock.patch.object(
            scripts.permissions.scoped_github, "_api", side_effect=failure
        ) as api,
        pytest.raises(subprocess.CalledProcessError),
    ):
        _run("issue-comment", ["Body"])
    assert api.call_count == 1

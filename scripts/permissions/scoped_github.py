"""Repository-bound GitHub operations for a separately trusted host helper."""

import json
import os
import pathlib
import pwd
import re
import subprocess
from typing import cast
import urllib.parse

_GH = "/usr/bin/gh"
_REPO_PATTERN = r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+"
_BRANCH_PATTERN = r"[1-9][0-9]*-[a-z0-9]+(?:-[a-z0-9]+)*"
_SCOPE_QUERY = """query($owner: String!, $name: String!, $head: String!) {
  repository(owner: $owner, name: $name) {
    nameWithOwner
    isFork
    defaultBranchRef { name }
    pullRequests(first: 2, headRefName: $head, states: OPEN) {
      totalCount
      nodes {
        id
        number
        state
        headRefName
        baseRefName
        headRepository { nameWithOwner }
        baseRepository { nameWithOwner }
        autoMergeRequest { enabledAt }
        mergeQueueEntry { id }
        isDraft
      }
    }
  }
}"""
_READY_QUERY = """mutation($id: ID!) {
  markPullRequestReadyForReview(input: { pullRequestId: $id }) {
    pullRequest { id isDraft }
  }
}"""
_READ_ACTIONS = {
    "repo-read",
    "branch-read",
    "protection-read",
    "rulesets-read",
}
_MUTATIONS = {
    "issue-edit": 2,
    "issue-comment": 1,
    "pr-create": 2,
    "pr-edit": 2,
    "pr-comment": 1,
    "pr-ready": 0,
}


def _api(
    method: str,
    endpoint: str,
    payload: dict[str, object] | None = None,
    *,
    paginate: bool = False,
) -> object:
    home = pathlib.Path(pwd.getpwuid(os.getuid()).pw_dir)
    env = {
        "HOME": str(home),
        "PATH": "/usr/bin:/bin",
        "GH_CONFIG_DIR": str(home / ".config/gh"),
        "GH_HOST": "github.com",
        "GH_PROMPT_DISABLED": "1",
        "GH_NO_UPDATE_NOTIFIER": "1",
    }
    command = [
        _GH,
        "api",
        "--hostname",
        "github.com",
        "--method",
        method,
        endpoint,
    ]
    if payload is not None:
        command.extend(["--input", "-"])
    if paginate:
        command.extend(["--paginate", "--slurp"])
    result = subprocess.run(
        command,
        cwd="/",
        env=env,
        input="" if payload is None else json.dumps(payload),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def _mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(
        isinstance(key, str) for key in value
    ):
        raise ValueError("Expected a GitHub response object")
    return cast(dict[str, object], value)


def _positive_number(value: object) -> int:
    if type(value) is not int or value < 1:
        raise ValueError("Expected a positive GitHub number")
    return value


def _validate_scope(repo: str, branch: str) -> None:
    if (
        not re.fullmatch(_REPO_PATTERN, repo)
        or repo.split("/")[1] in {".", ".."}
        or not re.fullmatch(_BRANCH_PATTERN, branch)
    ):
        raise ValueError("Expected a repository and a non-main issue branch")


def _verify_repository(repo: str, value: object) -> None:
    name = _mapping(value).get("nameWithOwner")
    if name != repo:
        raise ValueError("GitHub repository does not match the binding")


def _graphql(query: str, variables: dict[str, object]) -> dict[str, object]:
    result = _mapping(
        _api("POST", "graphql", {"query": query, "variables": variables})
    )
    if "errors" in result:
        raise ValueError("GitHub GraphQL returned errors")
    return _mapping(result.get("data"))


def _open_pr(repo: str, branch: str) -> dict[str, object] | None:
    _validate_scope(repo, branch)
    owner, name = repo.split("/")
    data = _graphql(
        _SCOPE_QUERY, {"owner": owner, "name": name, "head": branch}
    )
    repository = _mapping(data.get("repository"))
    _verify_repository(repo, repository)
    if (
        repository.get("isFork") is not False
        or _mapping(repository.get("defaultBranchRef")).get("name") != "main"
    ):
        raise ValueError("Expected a non-fork repository with default main")
    prs = _mapping(repository.get("pullRequests"))
    nodes = prs.get("nodes")
    total = prs.get("totalCount")
    if (
        not isinstance(nodes, list)
        or type(total) is not int
        or total != len(nodes)
        or total > 1
    ):
        raise ValueError("Cannot establish a unique open pull request")
    if not nodes:
        return None
    pr = _mapping(nodes[0])
    _verify_pr(repo, branch, pr)
    return pr


def _verify_pr(repo: str, branch: str, pr: dict[str, object]) -> None:
    _verify_repository(repo, pr.get("headRepository"))
    _verify_repository(repo, pr.get("baseRepository"))
    if (
        pr.get("headRefName") != branch
        or pr.get("baseRefName") != "main"
        or pr.get("state") != "OPEN"
    ):
        raise ValueError("Pull request does not match the approved branch/base")
    if (
        "autoMergeRequest" not in pr
        or pr["autoMergeRequest"] is not None
        or "mergeQueueEntry" not in pr
        or pr["mergeQueueEntry"] is not None
    ):
        raise ValueError(
            "Cannot confirm auto-merge and merge queue are inactive"
        )
    _positive_number(pr.get("number"))
    if not isinstance(pr.get("id"), str) or not pr["id"]:
        raise ValueError("Pull request ID unavailable")
    if type(pr.get("isDraft")) is not bool:
        raise ValueError("Pull request draft status unavailable")


def _validate_issue_scope(repo: str, branch: str, issue: int) -> None:
    _validate_scope(repo, branch)
    if (
        type(issue) is not int
        or issue < 1
        or not branch.startswith(f"{issue}-")
    ):
        raise ValueError("Expected an approved issue binding")


def check(repo: str, branch: str, issue: int) -> dict[str, object] | None:
    """Confirm the open issue, repository, default branch and PR safeguards.

    Returns:
        The verified open pull request if one exists, otherwise None.

    Raises:
        ValueError: Scope or remote evidence is invalid or unavailable.
        OSError: The trusted GitHub CLI could not be executed.
        subprocess.CalledProcessError: A GitHub request failed.
    """
    _validate_issue_scope(repo, branch, issue)
    pr = _open_pr(repo, branch)
    _verify_issue(repo, issue)
    return pr


def _verify_issue(repo: str, issue: int) -> None:
    issue_data = _mapping(_api("GET", f"repos/{repo}/issues/{issue}"))
    if (
        issue_data.get("repository_url")
        != f"https://api.github.com/repos/{repo}"
        or _positive_number(issue_data.get("number")) != issue
        or issue_data.get("state") != "open"
        or "pull_request" in issue_data
    ):
        raise ValueError("Expected the approved open issue in this repository")


def _read(repo: str, branch: str, action: str) -> None:
    root = f"repos/{repo}"
    repository = _mapping(_api("GET", root))
    if repository.get("full_name") != repo:
        raise ValueError("GitHub repository does not match the binding")
    paths = {
        "branch-read": f"{root}/branches/{urllib.parse.quote(branch, safe='')}",
        "protection-read": f"{root}/branches/main/protection",
        "rulesets-read": f"{root}/rulesets",
    }
    value = (
        repository
        if action == "repo-read"
        else _api("GET", paths[action], paginate=action == "rulesets-read")
    )
    print(json.dumps(value, indent=2))


def _issue_mutation(
    repo: str, issue: int, action: str, args: list[str]
) -> None:
    endpoint = f"repos/{repo}/issues/{issue}"
    if action == "issue-edit":
        result = _api("PATCH", endpoint, {"title": args[0], "body": args[1]})
    else:
        result = _api("POST", f"{endpoint}/comments", {"body": args[0]})
    print(json.dumps(result))


def _pr_create(repo: str, branch: str, args: list[str]) -> None:
    result = _mapping(
        _api(
            "POST",
            f"repos/{repo}/pulls",
            {
                "title": args[0],
                "body": args[1],
                "head": branch,
                "base": "main",
                "draft": True,
            },
        )
    )
    number = _positive_number(result.get("number"))
    print(f"https://github.com/{repo}/pull/{number}")


def _pr_mutation(
    repo: str, pr: dict[str, object], action: str, args: list[str]
) -> None:
    number = _positive_number(pr.get("number"))
    if action == "pr-edit":
        result = _api(
            "PATCH",
            f"repos/{repo}/pulls/{number}",
            {"title": args[0], "body": args[1]},
        )
    elif action == "pr-comment":
        result = _api(
            "POST", f"repos/{repo}/issues/{number}/comments", {"body": args[0]}
        )
    else:
        if pr["isDraft"] is not True:
            raise ValueError("Pull request is already ready for review")
        ready = _graphql(_READY_QUERY, {"id": pr["id"]})
        result = _mapping(
            _mapping(ready.get("markPullRequestReadyForReview")).get(
                "pullRequest"
            )
        )
        if result.get("id") != pr["id"] or result.get("isDraft") is not False:
            raise ValueError("Cannot confirm pull request readiness")
    print(json.dumps(result))


def run(
    repo: str, branch: str, issue: int, action: str, args: list[str]
) -> None:
    """Execute one fixed action within the approved GitHub issue scope.

    Raises:
        ValueError: The action, scope or remote evidence is invalid.
        OSError: The trusted GitHub CLI could not be executed.
        subprocess.CalledProcessError: A GitHub request failed.
    """
    _validate_issue_scope(repo, branch, issue)
    if action in _READ_ACTIONS and not args:
        _read(repo, branch, action)
        return
    if action not in _MUTATIONS or len(args) != _MUTATIONS[action]:
        raise ValueError("Unsupported GitHub action or arguments")
    if any(not isinstance(arg, str) or "\0" in arg for arg in args):
        raise ValueError("Expected literal text arguments")
    if (action.endswith("-edit") or action == "pr-create") and not args[
        0
    ].strip():
        raise ValueError("A nonempty title is required")
    pr = check(repo, branch, issue)
    if action.startswith("issue-"):
        _issue_mutation(repo, issue, action, args)
    elif action == "pr-create" and pr is None:
        _pr_create(repo, branch, args)
    elif action != "pr-create" and pr is not None:
        _pr_mutation(repo, pr, action, args)
    else:
        raise ValueError("Pull request state does not permit this action")

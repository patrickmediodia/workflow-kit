# Artifacts and work records

## Documentation and work records

Keep documentation clear, concise, and easy to scan. Use plain language, avoid
repetition, and include only the context and examples readers need.

Keep current project instructions, constraints and reusable guidance in the
repository, including useful architecture decision records, migration guides,
changelogs and explicitly requested deliverables. By default, keep task-specific
audit reports, test snapshots and review summaries out of the working tree.

Record research findings, decisions and rationale, audit results, verification
outcomes and review summaries on the corresponding GitHub issue, including the
reviewed commit SHA and links to supporting evidence where applicable. Follow
[issue body and comments](#issue-body-and-comments) for what goes where.
Cross-link the issue and pull request. Keep native reviews and approvals on
the pull request and link them from the issue. Without GitHub, use the existing
work record.

Review changed documentation for stale snapshots and broken references. Before
removing a historical report, verify that its evidence is accessible from the
work record, preserve any guidance still needed and update affected links.
Flag the proposed removal and keep it pending if the evidence is inaccessible.

## Issue body and comments

The issue body states what is true now. Its comments record how it got there,
like a commit log.

- **Body.** Keep the stories, criteria, invariants, scope, risk, plan and the
  outcome of each decision current. Link decisions to the comments that
  explain them.
- **Comments.** Record changes, rationale, alternatives, research, approvals,
  verification results and review summaries.

Treat comments as append-only. Correct one by posting another that links to it.
Keep credentials out of all records, and private host or session data out of
public issues and comments. If any is posted, remove it, including from the
edit history, and note the removal in a new comment.

### Change the body

Get any approval the change needs under the [approval rules](approvals.md),
then save it in this order.

1. Post a numbered change comment.
2. Read the live body again, edit it to match and link the comment in its
   Status section as the latest change, and as the approval if it records a new
   one.
3. Confirm both on GitHub before proceeding.

The update is incomplete if Status does not link the newest change comment or
the body does not reflect every change so far. Finish it before other work.
Look for an existing issue or comment before retrying, so that each is posted
once.

For a new issue, create the issue, then post Change 1 with the research,
rationale and approval of the initial plan, and link it in Status. Until that
link is confirmed, the issue is incomplete and its approval is unrecorded.

Typos and formatting outside criteria and invariants, checkbox updates and
Status updates need no change comment.

### Change comments

```markdown
## Change 2: Short title

- **Before:** AC-003 "Exact previous wording"
- **After:** AC-003 "Exact new wording"
- **Why:** Reason, and the alternatives for a material decision
- **Approval:** Approver, date and what they approved, or "In scope of Change 1"
- **Supersedes:** Link to the earlier change or decision, if any
```

Quote criteria and invariants exactly and summarize other changes. When the
plan is replaced in full, include the previous body in a collapsed `<details>`
block. GitHub limits a comment to 65,536 characters, so split a longer one
and link the parts. Do not rely on GitHub's edit history, which can lose
revisions.

Without GitHub, keep the same split in the existing work record, with the
current state first and dated change entries after it. Tickets created before
this convention can keep their format.

## Ticket files

Use ticket-local IDs for user stories, acceptance criteria, invariants, tasks
and planned checks, whether recorded in an issue or its associated files.
Each ID must be unique within its ticket and artifact type, across all of the
ticket's files. For example, two separate tickets may each define `AC-001`,
but defining two acceptance criteria with that ID within the same ticket is
invalid, even when they appear in different files. Multiple references to the
same artifact are allowed.

Keep an artifact's ID stable when editing its content or reordering the
artifacts. Once an ID is retired, never assign it to another artifact.

Use the appropriate reference for the artifact's location.

| Reference | Meaning |
| --- | --- |
| `AC-001` | Criterion in the current ticket |
| `#38/AC-001` | Criterion in ticket #38 of the current repository |
| `owner/repo#38/AC-001` | Criterion in ticket #38 of the specified repository |

An unqualified reference to an artifact in another ticket is ambiguous. Use
the ticket prefix for cross-ticket references and include the repository
when referencing another repository. These are documentation conventions.
If you assign IDs to review findings, their scope remains local to the review
report.

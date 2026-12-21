# Workflow documentation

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

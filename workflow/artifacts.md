# Artifacts and work records

## Writing

Follow these rules from the first draft of any documentation, guide, agent
instruction, issue, pull request, comment, brief or handoff. They do not cover
code comments or chat replies.

- **Make every sentence earn its place.** It must tell the reader something to
  do, or help them decide or fix something. Otherwise, cut it. Facts needed to
  judge a risk help them decide.
- **Start with what the reader must do or decide.** Put a condition or goal
  before its action: "If CI fails, stop."
- **Keep kinds of text apart.** Give steps, reference facts and explanation their
  own sections, and link between them.
- **Number steps whose order matters.** Start each with a verb and give it one
  action, or one routine pair such as "preview, then apply".
- **Bullet separate rules.**
- **Keep reasoning as prose.**
- **Use short, active sentences and everyday words.** Give each thing one name.
- **Say each thing once.** Link to it from elsewhere.

When you edit rules, compare the old and new text rule by rule. Keep each
condition, limit and exception that you do not mean to change. List each rule you
dropped or changed.

## Documentation and work records

Keep lasting guidance in the repository, such as project instructions,
constraints, decision records, migration guides, changelogs and requested
deliverables. By default, keep task-specific audit reports, test snapshots and
review summaries out of the working tree.

Record those, with research, decisions and verification results, on the GitHub
issue, or in the existing work record without GitHub:

- Give the reviewed commit SHA and evidence links.
- Follow [issue body and comments](publication.md#issue-body-and-comments).
- Cross-link the issue and pull request. Keep native reviews and approvals on
  the pull request and link them from the issue.

Before you remove a historical report, confirm that its evidence is accessible
from the work record. If it is not, flag the removal and keep it pending.
Preserve guidance that is still needed, and update links.

## Ticket files

Give user stories, acceptance criteria, invariants, tasks and planned checks
IDs, such as `AC-001`, unique within their ticket. Keep an ID when its text or
order changes, and never reuse a retired one. To refer to another ticket, add
its number: `#38/AC-001`, or `owner/repo#38/AC-001` for another repository.

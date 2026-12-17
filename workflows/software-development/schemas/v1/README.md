# Structured ticket contract v1

A ticket opts in with `schemaVersion: 1` in `ticket.json`. That number selects
this contract. `workflowVersion` selects the workflow definition and can have
a different value. Use this directory as a pinned set of Draft 2020-12 schemas.
An explicit unknown schema version or a missing version on a v1 artifact fails
validation against v1. Tickets without opt-in retain their existing format.
The readiness CLI still reads explicit `completedSteps` against its supplied
workflow definition. It does not consume this contract or infer completion.

Schemas use stable URI identifiers. Register the local files by their
`$id` before validation. Resolve the relative references from that registry
without fetching the identifiers. The shared `common.schema.json` contains
reusable definitions. Enable format assertions for `date-time` (RFC 3339)
and `uri` (RFC 3986). Workflow Kit packages these schemas with its
Draft 2020-12 validator and both format checkers for offline use.

## Stage inputs and file locations

Paths are relative to the ticket directory. Each listed file has cardinality
one per location unless stated otherwise. Each JSON row names a schema file
without its `.schema.json` suffix. The order below follows dependencies.
Artifacts with independent prerequisites may be prepared in parallel. If a
required file, reference or decision is missing, record that path, ID or
decision as a gap for the dependent stage.

| Path | Schema | When required and what it uses |
| --- | --- | --- |
| `ticket.json` | [ticket](ticket.schema.json) | From draft onward. Set identity and the active plan revision. Append explicit decisions as they occur. Add the issue binding only after GitHub assigns a number. |
| `plan/problem-statement.json` | [problem-statement](problem-statement.schema.json) | Before research. Define the problem and intended outcome. |
| `plan/research.json` | [research](research.schema.json) | Before the research approval. Cite sources and record the recommended direction. The owner decision cites the reviewed research. |
| `plan/user-stories.json` | [user-stories](user-stories.schema.json) | After research approval. Use the agreed direction and problem statement. |
| `plan/risk-assessment.json` | [risk-assessment](risk-assessment.schema.json) | After research approval and technical exploration. Record applicable review route, specialists and human gates. |
| `plan/acceptance-criteria.json` | [acceptance-criteria](acceptance-criteria.schema.json) | After stories. Specify observable outcomes and link them to the stories they cover. |
| `plan/technical-plan.json` | [technical-plan](technical-plan.schema.json) | After criteria and risk assessment. Link tasks and planned checks to criteria. Preserve technical exploration conclusions in the scope, task and check choices. |
| `plan.md` | Markdown | After all six planning artifacts for the revision. The owner reads and approves the exact rendered plan before issue publication and implementation. |
| `implement/attempt/<N>/summary.json` | [implementation-summary](implementation-summary.schema.json) | Each implementation attempt, after plan approval and issue binding. Record changed paths, completed task IDs, deviations, decisions and gaps. |
| `<stage>/attempt/<N>/checks.json` | [checks](checks.schema.json) | Wherever a local result is claimed in implementation or review. Record the actual results against the planned check IDs. An unresolved required check is a gap. |
| `implement/attempt/<N>/self-review.json` | [self-review](self-review.schema.json) | Each implementation attempt, after summary and the local checks it cites. Record criterion coverage and findings. |
| `review/attempt/<N>/independent.json` | [review-report](review-report.schema.json) | Independent route after current self-review. Set role `independent`. The self-only route needs no separate reviewer report. |
| `review/attempt/<N>/brief.json` | [review-brief](review-brief.schema.json) | Council route after current self-review and before dispatch. Freeze criteria, check IDs, specialists and reviewed inputs. |
| `review/attempt/<N>/council-{a,b,c}.json` | [review-report](review-report.schema.json) | Council route. Exactly three original reports from distinct reviewers on the same brief. Set role `council`. |
| `review/attempt/<N>/specialist-<role>.json` | [review-report](review-report.schema.json) | One per required specialist on the same brief. Set role `specialist` and match `specialty` to the required role. |
| `review/attempt/<N>/synthesis.json` | [synthesis](synthesis.schema.json) | Council route after final council reports and required specialist reports. Preserve the record from the point of synthesis. |
| `review/attempt/<N>/classification/<M>.json` | [classification](classification.schema.json) | All routes after routed review and fixes. Use a fresh classifier per assessment. Within each review attempt keep each classifier assessment, starting at `1`. Later assessments state why they ran. |
| `review/attempt/<N>/ci.json` | [ci](ci.schema.json) | When required CI is reported. Use the CI run and check results for the reviewed source. |
| `review.md` | Markdown | When the workflow requires `prepare-review`, the assigned worker follows the [current review-artifact skill](../../../../skills/review-artifact/SKILL.md) using verified synthesis. |
| `review/attempt/<N>/publication.json` | [publication](publication.schema.json) | When reporting the linked pull request or its publication gap. Keep it separate from review conclusions. If a review brief is published, cite its pinned artifact. |
| `ticket.json#decisions` | [ticket](ticket.schema.json) | Add a distinct explicit merge approval only once applicable coverage is current and the designated human has made that decision. Deployment and merge execution follow the existing workflow. |

A planning handoff has its six planning artifacts and the rendered plan, with
the decisions that have actually happened. It requires no implementation,
review, classification, CI or pull request artifacts.

## Identity, revisions and evidence

- Set a stable lowercase hyphenated draft ID and slug when starting the draft.
  The published `id` and `issue.draftId` retain that ID. Use
  `<number>-<slug>` as the stable `issue.directory` basename after publication,
  padding the assigned issue number to at least three digits. Drafts live at
  `tickets/draft-<slug>/`. Until the domain cutover, publish directly under
  `tickets/`. After cutover, publish under `tickets/<primary-domain>/` using
  the [project publication rules](../../../../docs/workflow.md#publish-a-ticket).
  Store the basename in `issue.directory` in either layout. Keep the path, ID,
  slug and basename through title and label changes. The publication binding
  preserves the repository, original draft ID, plan approval revision and the
  exact ticket-relative reference to `plan.md` authorized before issue creation,
  even if the active plan changes.
- Append human decisions to `ticket.json` in recorded order. Each gives the
  actor, gate, outcome, time, plan revision and pinned input references.
  Pin the approved research and plan using ticket-relative paths and the
  reviewed bytes. Retain those original references and decisions on
  publication. Pre-action and merge decisions also name the covered source
  commit. A revision references the applicable human decision and exact
  input bytes.
  A rejection, withdrawal or approval changes the effective decision only
  for the applicable gate and inputs. Review verdicts, recommendations,
  publication and classification do not grant human approval.
- Planning artifacts identify the ticket and plan revision. Arrays retain
  author order. IDs use a fixed prefix and at least three decimal digits
  (`US-`, `AC-`, `TASK-`, `V-`). Each record ID is unique in its kind
  within the ticket; carry an ID forward across revisions when it still
  represents the same item. Each criterion links to stories in that revision,
  each task links to criteria and planned checks in that revision, and each
  planned check links to criteria it covers. Each story needs criterion
  coverage and every criterion needs both a task and a check. A task's checks
  collectively cover the task's criteria. Result IDs point to planned checks
  and occur at most once within a single check record. Findings use `F-`
  and at least three digits, unique within the report.
- Attempts start at 1 per stage and advance on retry. Starting a new plan
  revision leaves prior attempts intact. Each attempt artifact identifies the
  ticket, stage, attempt, plan revision and reviewed source commit and plan
  artifact. The path and binding agree. Reports on a council attempt cite
  the same brief as synthesis. The self-review, review brief, independent
  report, council reports, specialist reports and synthesis each require
  the reviewed implementation summary. Council and specialist reports and
  synthesis also require the frozen brief. Classification names its base and
  head explicitly and pins the policy and evidence it uses, including any CI
  result relied on. If the head and reviewed source differ, reconcile the
  inputs before carrying evidence forward.
- Artifact references give a `scope`, a relative `path` and a `commit` or
  `sha256`. For `repository` scope, resolve the path from the repository
  root. For `ticket` scope, resolve it from the root for the enclosing
  document's ticket ID. For example, `plan/research.json` names the same
  ticket artifact before and after issue publication. A commit selects the
  file and its root at that revision. SHA-256 pins exact retained file bytes,
  so older plan revisions stay verifiable after editing. Compare a report's
  bindings and the referenced contents before accepting its coverage. Record
  evidence for pass and fail and a gap for pending checks
  or unverified criteria. A planned check alone never counts as a result.
- Freeze the original brief, reports and synthesis. Keep later CI,
  classification and publication separate. Later success can satisfy a
  current gate when policy and reviewed inputs permit. It leaves the
  original pending check, dissent and resolutions in the frozen synthesis.
  Record elapsed time, reported token usage and cost for review and
  classification attempts, using `unavailable` when the value is absent.

Schema checks cover individual documents. Artifact presence and cardinality,
ID coverage, cross-file references and digests, human authority, decision
history and freshness require semantic checks across the pinned inputs. See
[the offline examples](../../../../tests/fixtures/contracts/v1/README.md) for
the staged outcomes and failure locations.

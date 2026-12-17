# M3-2.5B technical exploration

Draft revision 1 · Source baseline `5474d50749cb1cc1e7695b69e0c3b5baa01b2245`

Follow the [approved direction](../research-approval.md) in one reversible
change. Extract two independent operations into the engine, then move the
v1 rules together into the installed software development workflow. Keep
both existing Python entry points and the CLI. The
[criteria](acceptance-criteria.json) measure compatibility against this merge,
which includes #33's package mapping and #37's argument binding fixes.

## Ownership and dependency direction

Use ordinary modules in the [two mapped packages](../../../docs/design.md#distribution-and-v1-schema-validation).
The names below are proposals. The engine's public ticket adapter loads the
workflow. Workflow code imports only generic engine facilities and its own
modules. Neither the generic facilities nor package initializers load policy.

- **Files (AC-007–009).** Extract the operations in
  [TicketContext](../../../src/workflow_kit/ticket_context.py) into
  `workflow_kit.files`. Resolve each supplied root and relative path, reject
  absolute, empty, parent and backslash paths and check containment after
  resolving symlinks. List sorted child names, require regular files before
  reading, cache successful bytes by resolved path per validation and expose
  SHA-256 over bytes. Preserve distinct missing, inaccessible and invalid
  outcomes. The workflow selects roots, handles optional absence, rejects
  redirected history folders and rechecks containment within each retained
  revision. A path inside the ticket can still escape its revision.
- **Git (AC-005–006, AC-010–011).** Split
  [LocalGit](../../../src/workflow_kit/ticket_git.py) at the tree and blob
  boundary. In `workflow_kit.local_git`, expose worktree discovery, full
  local commit verification, iteration over regular paths and reads by
  commit and path. Keep byte paths, NUL-delimited tree parsing, modes
  100644 and 100755, per-instance object caches and the existing 30-second
  subprocess timeout. Retain the scrubbed environment, disabled prompts,
  protocols, lazy fetch and replacements. Never retry against checkout data.
  Keep tree failures distinct from unreadable blobs.
- **Evidence (AC-003, AC-005–007).** Move ticket root discovery and pin
  interpretation to the workflow. Repository pins bypass ticket discovery.
  For ticket pins scan all candidate ticket.json blobs, including the tree
  root. Ignore malformed and schema-invalid records. An unreadable candidate
  prevents proving uniqueness even after a match. Cache completed matches
  by commit and stable ID, require exactly one, and compare applicable plan
  bytes against the cited revision. Attach failures at the original citation.
- **Policy (AC-001–004, AC-013).** Move context, planning, approvals and
  attempts into sibling workflow modules. Preserve publication checks,
  cross-record coverage, ordered approval replay, withdrawal and research
  reuse rules. **Retain every attempt and validate its evidence.** A final
  synthesis cannot replace the sequence needed to verify retries, provider
  consistency, classification, the strongest required route or publication.
  Changing retention or replay requires separate scope and approval.
  Planning still permits pre-render validation absent a required plan pin.
  Full validation requires the rendered plan and checks later attempts.

## Keeping the adapter callable

[Both validators](../../../src/workflow_kit/ticket_validation.py) currently
import context and approvals at module load. Full validation also imports
attempts before checking the registry. Redirecting those imports in place
could break CLI startup or leak import exceptions before diagnostics.

1. Keep the public signatures and engine Diagnostic type. Check the existing
   [v1 loader](../../../src/workflow_kit/ticket_schemas.py) first. Load the
   complete required workflow implementation inside the guarded call before
   opening the ticket. Use explicit module imports so missing modules are
   identifiable. Map only known missing workflow modules to installation
   diagnostics. Propagate unrelated dependency errors as required by the
   [installation tests](../../../tests/test_schema_installation.py).
2. Use workflow-local contracts for schema checks and the existing engine
   registry for strict JSON, pointers and diagnostics. Retain only successful
   registry loads across calls. Keep all ticket data and Git caches local to
   a single validation. Return the same sorted, deduplicated diagnostic tuple.
3. Re-export the original class and function objects from
   `workflow_kit.ticket_context` and `workflow_kit.ticket_approvals` for
   direct consumers. Keep these compatibility modules out of CLI startup.
   Move `check_pins` intact. A forwarding method can add a stack frame,
   change dispatch or accept invalid arguments before reading evidence.
   Preserve [the call tests](../../../tests/test_ticket_validation.py)
   including malformed calls and recursion depth (AC-012–015, AC-017–018).

Extracting only the readers would leave identity and approval policy in the
engine. Moving everything would make unrelated file and Git consumers load
ticket code. A plugin registry adds discovery and installation failure modes
without a second workflow requiring them. Keep today's schema bytes,
distribution mapping, readiness semantics and ticket layouts unchanged.

## Suggested sequence and checks for implementation

1. Capture baseline Python tuples and CLI stdout, stderr and exits 0/1/2
   against identical fixture paths. Include simultaneous broken links,
   escaped pointers, withdrawn approvals, rehashed reordered research,
   a revised plan, failed checks, retry history and invalid later attempts.
   Check input bytes and that recorded commands never run (AC-001–004,
   AC-012–015).
2. Extract files and Git separately. Run clean subprocesses on unrelated
   data with ticket and workflow imports blocked. Check cache lifetime,
   nonregular and escaping paths, real commits, replacement isolation,
   unavailable Git and timeout handling. Replay the
   [historical matrix](../../../tests/test_validation_matrix.py) including
   moved, duplicate and unreadable candidates and missing objects with
   matching current bytes (AC-005–011).
3. Move policy and switch the adapter together. Repeat comparisons outside
   the checkout for editable, clean wheel and sdist-built wheel installs.
   Inspect package contents and compare schema bytes. Remove required modules
   individually, break unused references and formats, verify failure before
   ticket reads and same-process recovery after repair. Compare status, next
   and graph with a healthy install (AC-016–018). Run locked Ruff checks,
   strict type checks across both packages, prime the wheel builder, then
   run the locked pytest suite.

## Preliminary risk for the next worker

Recommend **Standard** while the move remains bounded, compatible and
reversible. Incorrect historical selection could accept unverified evidence.
Eager imports could disable unrelated commands for installed users. Require
fresh independent review of those paths alongside self-review and mandatory
checks. Revert the single change to restore the baseline without migrating
tickets or reverting #33.

Treat any parity difference as a defect to resolve. If a compatibility,
operational or approval-authority change is intended, return to planning for
scope approval and reassess at least Elevated with council, applicable
specialists and synthesis. Severe or irreversible impact requires Critical.
The [workflow](../../../docs/workflow.md#risk-changes-which-steps-are-required)
retains human gates and stronger requirements.

This exploration inspected repository code and tests. External users of
undocumented imports are unknown. The comparisons above remain future
verification. The separate risk assessment precedes the technical plan.

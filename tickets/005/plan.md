# Inspect workflow progress, ready steps and dependencies

Milestone 2, revision 1. Approved by the product owner.

## Scope and research

Read-only status and next commands evaluate explicit dependencies across four example stages. A static diagram uses the same validated workflow. Only an explicit graph output command updates documentation. Defer execution visualization. A host coordinates reviews manually. The CLI does not dispatch agents, write state, grant approvals, apply profiles or migrate tickets.

Borrow explicit prerequisites from [OpenSpec](https://openspec.dev/docs/schemas/schema-yaml). Use [safe YAML loading](https://yaml.dev/doc/ruamel.yaml/api/), [Python JSON hooks](https://docs.python.org/3.14/library/json.html) for strict decoding, and [graphlib](https://docs.python.org/3.14/library/graphlib.html) for cycle detection after checking references. Use [Mermaid flowcharts](https://mermaid.js.org/syntax/flowchart.html) for stage subgraphs with distinct node IDs and labels.

## User stories

- **US-001** As a contributor, I want to see completed and blocked steps so that I can resolve unmet prerequisites.
- **US-002** As an orchestrator, I want all ready steps in a predictable order so that I can delegate independent work in parallel.
- **US-003** As a maintainer, I want independent verdicts and a record of disagreements so that I can assess risks before merging.
- **US-004** As a contributor, I want a workflow diagram generated from the definition so that I can understand dependencies and detect outdated documentation.

## Acceptance criteria

- [ ] **AC-001 · US-001, US-002** Both `workflow status TICKET --workflow FILE` and `workflow next TICKET --workflow FILE` take explicit JSON and YAML paths. YAML declares a name, positive integer version, nonempty stages and steps mappings, globally unique step IDs and optional step-level `requires` lists. Only explicit dependencies constrain work, including across stages. JSON supplies a nonempty string id, matching workflow and workflowVersion, and a list of unique completedSteps.
- [ ] **AC-002 · US-001, US-002** Status shows each step’s stage, completed/ready/blocked state and unmet direct prerequisites. Next shows all and only ready steps. Both offer text and deterministic `--json` in YAML declaration order, report completion when no work remains, exit 0 on success and leave files unchanged.
- [ ] **AC-003 · US-001, US-002** Missing or malformed files, duplicate keys, unsupported workflow fields, unknown or repeated prerequisites, cycles, mismatched workflow or version, and unknown or inconsistent completions exit 1 with contextual stderr, no partial stdout or traceback. Legacy tickets lacking explicit state get a clear diagnostic. Preserve help, version and usage exit 2.
- [ ] **AC-004 · US-001, US-002** A four-stage example demonstrates parallel work and a join. Installed CLI tests outside the checkout cover fresh, partial, complete and invalid states, unchanged files and repeatable JSON. Fresh-clone install, Ruff format, lint, strict mypy and pytest pass.
- [ ] **AC-005 · US-003** Reusable guidance in `docs/workflow.md` and this ticket demonstrate the council process below. The linked pull request records checks, gaps and dissent.
- [ ] **AC-006 · US-004** `workflow graph FILE` validates YAML through the same loader as status and next. Without a ticket it emits deterministic Mermaid source to stdout. Every stage has a subgraph, every step a stable, unique, syntax-safe ID and readable label. Edges run from prerequisites to dependents exactly as declared. Never infer stage order, conditional branches or reviewer replicas. The product owner requested simple draw.io-like styling. Keep dark labels, thin outlines, transparent stages and straight connector segments. The product owner also requested a visible distinction between human approval, agent work and orchestration. Accept an optional step-level `actor` of `human`, `agent` or `orchestrator`. Reject invalid values. Show declared actors in text with distinct muted colors and use diamonds for human steps. Keep unassigned steps as neutral white rectangles. Never infer actors from names. Actor metadata does not change readiness, grant approval or dispatch work. Exact layout depends on the Mermaid renderer.
- [ ] **AC-007 · US-004** `workflow graph FILE --output DOC` replaces only the fenced Mermaid section between one ordered pair of standalone `<!-- workflow-graph:start -->` and `<!-- workflow-graph:end -->` lines in an existing Markdown file. Preserve all surrounding bytes. Repeated generation yields identical bytes. Missing, reversed or duplicate markers, missing files, input/output collisions, invalid definitions and I/O errors exit 1 with contextual stderr and leave files intact.
- [ ] **AC-008 · US-004** `workflow graph FILE --output DOC --check` never writes. Exit 0 if current and 1 with a diagnostic if stale or invalid. Without an explicit destination, `--check` exits 2. The checked-in example diagram passes the freshness check.

## Risk and compatibility

**Standard risk**. Incorrect readiness could prompt premature delegation. Diagram generation could overwrite prose or misrepresent the workflow. Validate before updating and use atomic replacement. Reject invalid inputs and verify cross-stage dependencies. Readiness means prerequisites are met. The host still enforces approvals. Keep older tickets and metadata intact. Reverting leaves ticket data unchanged. A security specialist is required because the CLI processes repository inputs and updates Markdown. Reassess additional specialist needs on scope changes, including breaking contracts or data migration. No migration or released contract changes are planned.

## Implementation and verification

1. Add strict loaders, validate the dependency graph and test invalid inputs (AC-001, AC-003).
2. Use a shared evaluator for both Typer commands. Document the example, add CLI tests and run all checks (AC-002 to AC-004).
3. Generate Mermaid from the validated model. Test explicit, absent and invalid actors. Show human approvals, agent work and an explicit `dispatch-reviews` orchestration step in the example. Verify the requested styling in the generated source and inspect a rendered example. Test exact node and edge coverage, stable IDs, syntax-safe labels, repeatability, marker handling, preserved prose, failed writes, freshness and stale checks. Add a checked-in diagram and regeneration commands (AC-006 to AC-008).
4. Document the host review procedure, self-review and freeze the revision and evidence (AC-004, AC-005).
5. **Council review**. Give three fresh reviewers the identical brief, revision, criteria, inputs and checks. Keep reviews isolated until all three JSON reports are locked. Each records identity, attempt, revision, verdict and pass/fail/unverified evidence for every criterion, including reproduction steps and gaps. Preserve locked reports unchanged.
6. **Specialist review**. Obtain a separate mandatory security verdict for the same revision covering untrusted input parsing, Mermaid injection and safe document updates. Record any additional risk-triggered specialist verdicts separately. Specialists supplement the council.
7. **Synthesis**. A separate worker verifies revision and coverage, reproduces disputed findings and records each disposition with evidence. Preserve minority concerns and original reports. Require three current approvals and all required specialist approvals. No majority override. Unresolved failures or missing required evidence block approval. Rework, invalidate stale reviews and repeat affected checks. After three unsuccessful attempts, escalate to the product owner with evidence and options.
8. Publish the linked pull request with checks, gaps and review evidence. Wait for separate human approval before merging through GitHub.

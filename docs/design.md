# Workflow Kit design

These decisions guide implementation. The file names and YAML below illustrate
the intended interface. For the supported fields and a runnable workflow,
see the [four-stage example](../examples/README.md). Ticket 001 is a manual
example.

## Boundaries

The Python engine resolves dependencies, validates data and renders results.
A workflow defines the development process. A person or host agent performs
the work. The engine needs no model, proprietary agent memory or particular
host. The default [software development workflow](workflow.md) covers Plan,
Implement, Review/Test and Deploy.

The design borrows artifact dependencies from
[OpenSpec](https://openspec.dev/docs/schemas/schema-yaml). Building the engine
ourselves lets us learn how to implement portable handoffs while keeping
ticket data independent of any agent's session.

| Planned location in Workflow Kit | Owner and purpose |
| --- | --- |
| `src/workflow_kit/` | Generic CLI, dependency engine, validation, rendering and distribution |
| `workflows/software-development/` | Default workflow, stage instructions, schemas and Jinja templates |
| `skills/` | Built-in activity guides reusable across workflows |
| `knowledge/` | Shared reference material such as user story conventions |
| `docs/` and `tests/` | Design decisions and verification |

Use uv with `pyproject.toml` and a committed `uv.lock`. Configure Ruff for
formatting, Google docstrings, imports and naming. Run strict mypy and pytest
on the implementation as it lands. See [contributor guidance](../AGENTS.md).

## Distribution and v1 schema validation

The `workflow-kit` distribution maps `workflow_kit` to `src/workflow_kit` and
`workflow_kit_software_development` to `workflows/software-development` with
setuptools. Keep authoritative v1 schemas in
[`workflows/software-development/schemas/v1/`](../workflows/software-development/schemas/v1/README.md).
Editable installs use those files in place. Wheels and source distributions
carry the same schema bytes. List any future Python subpackage explicitly in
`pyproject.toml` and declare any new package data there.

Build release artifacts from a clean checkout. Setuptools can reuse staged
files in an existing `build/` directory, including schema files removed from
the source between builds.

The workflow package owns the expected v1 schema inventory. On first ticket
validation, the engine checks the whole inventory, including schema references
and required formats, before reading the ticket. Validation resolves
references offline from package resources and caches only a successful load
within each process. Installation errors identify the resource to repair.
Readiness and diagram rendering use explicit workflow state and do not load
ticket schemas.

The strict type check stages only the workflow's Python sources under their
import package name because mypy cannot analyze the hyphenated directory as a
Python package. Build and test instructions are in the
[contributor check commands](../README.md#check-a-change).

## From a step to a readable plan

Stages group steps. A step can produce multiple artifacts, or only a decision.
Dependencies form a directed acyclic graph. Independent steps can proceed in
either order. Reject unknown dependencies and cycles before starting work.

This proposed extension adds skills, instructions and outputs. These fields
are outside the current CLI format.

```yaml
name: software-development
version: 1
stages:
  plan:
    skills:
      available: [research]
    steps:
      problem-statement:
        outputs:
          problem-statement:
            schema: schemas/problem-statement.yaml
      user-stories:
        requires: [problem-statement]
        instructions: instructions/user-stories.md
        skills:
          required: [user-stories]
          available: [story-splitting]
        outputs:
          user-stories:
            schema: schemas/user-stories.yaml
            template: templates/user-stories.md.jinja
```

1. Parse the YAML into JSON-compatible values and validate the definition.
   The active profile and any required approval gates also constrain when
   a step can run.
2. For ticket 001, the [problem statement](../tickets/workflow/001-document-workflow/plan/problem-statement.json)
   supplies context. The worker writes one JSON file per output. Follow the
   [ticket file conventions](workflow.md#ticket-files) to place shared and
   attempt-specific outputs. Validate each against its declared JSON Schema.
   A human or agent still evaluates whether the story is useful.
3. The first [story](../tickets/workflow/001-document-workflow/plan/user-stories.json) has ID `US-001`,
   role `contributor`, a goal and a benefit. A template can combine those
   fields in file order to produce this line from the [plan](../tickets/workflow/001-document-workflow/plan.md).

> **US-001** As a contributor, I want to discover the design from a fresh clone so that I can contribute without prior conversations.

The structured files are authoritative. Rendering must produce identical
Markdown for the same inputs and template version. Keep ticket identity,
workflow version, approval records and history in [ticket.json](../tickets/workflow/001-document-workflow/ticket.json).
A null version here indicates that the example predates a release.

## What a consuming project owns

Use managed vendoring. A project commits a pinned snapshot from a public
Workflow Kit GitHub Release under `.workflow/core/`. An explicit upgrade
replaces managed files and produces a reviewable diff. Keep project-owned
`.workflow/config.yaml`, custom skills, tickets and domain documents outside
that directory. Record the release, source commit and checksum for verification.

Use `AGENTS.md` as the entry point. Optional host adapters point there.
Readers discover project rules first, then stage guidance, then task-specific
materials. A fresh clone contains the default knowledge. Teams choosing
machine-specific dependencies manage their own reproducibility.

## Resolving skills

1. Read logical names from `workflow.yaml`. Combine the stage and step lists,
   deduplicate and give `required` precedence over `available`.
2. Use built-ins by default. A project can configure preferences, replace
   a skill or extend it with additional instructions. For example, in
   `.workflow/config.yaml` a project could specify the following.

   ```yaml
   skills:
     user-stories:
       extend: [.agents/skills/team-writing]
     research:
       replace: /opt/team/skills/research
   ```

3. Resolve relative paths from the project root and absolute paths directly.
   Report missing or malformed configured skills with the logical name and
   path. Never silently substitute a default. Users acquire and version
   external skills themselves.
4. Provide names, descriptions and paths first. Workers read each required
   [Agent Skill](https://agentskills.io/specification) and use descriptions to
   select relevant available skills. Optional step instructions add local
   expectations. Skill choices cannot waive output contracts or approvals.

## Open design choices

- Which fields identify a revision for stale checks and reviews?
- How should concurrent workers update shared ticket history safely?
- Which profile assignments ship by default, and how should the engine
  resolve dependencies excluded by a profile?
- How will hosts attest independent reviewer identity and human approval?
- Which schema file extension and CLI packaging format should the first release use?

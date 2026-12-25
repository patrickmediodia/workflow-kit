# Architecture and maintainability

Challenge design choices that make the change unnecessarily complex, tightly
coupled, inconsistent with project conventions or difficult to evolve safely.

## Investigate

- Trace boundaries between domain rules, persistence, infrastructure and
  presentation. Check ownership of shared rules and state, dependencies,
  interfaces and failure responsibilities.
- Apply the project's
  [engineering principles](../implementation.md#engineering-principles).
  Examine repeated knowledge, indirect control flow, unused abstractions,
  duplicated behavior, implicit dependencies and unclear responsibilities.
- Compare plausible simpler designs against the approved requirements,
  existing callers and error handling. Look for future changes that would
  require coordinated edits in unrelated components.
- For each new rule that is only written down, ask whether a check could
  reasonably [enforce it](../implementation.md#enforce-rules).

## One job per file

This covers code, including tests and scripts. It does not cover generated or
vendored files, configuration or documentation.

1. List each file that is new or gains a function, method or class. Leave out
   files that were only moved or renamed.
2. In your handoff or report, give each file's job in one sentence. Say what the
   file is for, not what it contains. If no file is listed, say so.
3. Check every changed code file, listed or not, for several jobs.

A file has several jobs if it has parts that change for different reasons and
would each make sense in a file of their own. Reading uploads and drawing the
results page are two jobs. These are one job:

- A long file about one subject, such as the tests of one feature
- An entry point that only connects other parts

It is blocking if the change creates a file with several jobs or adds a job to
an existing file. The finding must name the parts and their lines, why each
would change, and where the added part would go. It is advisory if:

- you cannot name all of these
- the file already had those jobs. Suggest a follow-up instead of splitting it
  in this change
- the file must stay whole for a stated technical reason, such as a script that
  is shipped alone

## Evidence

Identify the affected design boundary, actual dependency or duplicated rule
and the consequence for the present change. When proposing a simpler design,
explain how it would preserve required behavior and assess its trade-offs.

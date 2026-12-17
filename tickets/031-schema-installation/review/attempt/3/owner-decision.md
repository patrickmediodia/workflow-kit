# Product owner decision for issue #31 · 2026-12-17

The product owner classified the three confirmed findings below as non-blocking
edge-case limitations for this shipment and deferred fixes. The owner requested
this ticket record and follow-up in `docs/backlog.md`.

1. **Local URI references (AC-003–AC-005).** Resolution can collapse empty path
   segments in `$ref` and `$dynamicRef`, selecting a different installed schema
   or accepting an unused missing target during preflight. The same finding
   covers absolute URIs with dot segments and relative paths under custom
   rootless schemes.
2. **Interrupted ZIP member read (AC-004–AC-005).** Both Python validation APIs
   can raise `EOFError`. The CLI aborts without naming the schema.
3. **Unavailable ZIP during resource acquisition (AC-004–AC-005).** If the
   archive becomes unavailable after its module is imported,
   `importlib.resources.files()` can fail before inventory validation. Both
   Python APIs raise, and the installed CLI prints a traceback.

The attempt 3 synthesis records AC-001 and AC-002 as passing and AC-003 through
AC-005 as failing under approved revision 1. All three council reviewers and the
offline validation specialist requested changes. The packaging specialist
approved its tested scope. [Escalation](escalation.md) ·
[Synthesis and reviewer verdicts](synthesis.json) ·
[Approved plan](../../../plan.md) · [Plan approval](../../../plan-approval.md)

Independent V-005, hosted Ubuntu 26.04 cold-cache CI, final classification,
the human review artifact, and separate human merge approval remain pending.

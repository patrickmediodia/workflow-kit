# Issue #31 paused after manual review attempt 4

**Owner decision pending.** The [synthesis](synthesis.json) requests changes on
frozen implementation `be3ed1a94db24f18c097e060baca5b99badb6013`. The
council recorded 0/3 approvals and the specialists approved both reviewed
scopes (2/2). [Council A](council-a.json) · [Council B](council-b.json) ·
[Council C](council-c.json) · [Packaging specialist](specialist-packaging.json) ·
[Offline validation specialist](specialist-offline-validation.json)

The [offline specialist](specialist-offline-validation.json) reproduced all
three targeted fixes with 15 regression cases that failed on the prior
published revision and passed on the candidate.

| Criteria | Verified fix and reproduction |
| --- | --- |
| AC-003–AC-005 | Exact local URI resolution for the original cases. In [registry tests](../../../../../tests/test_schema_registry.py), use `test_uri_references_select_the_exact_local_resource` and `test_relative_ids_use_the_same_uri_resolution`. In [installation tests](../../../../../tests/test_schema_installation.py), use `test_unused_reference_does_not_fall_back_to_similar_id`. |
| AC-004–AC-005 | Interrupted ZIP member reads produce a named diagnostic before ticket access. Use `test_interrupted_zip_member_read_precedes_ticket_reads` in the [installation tests](../../../../../tests/test_schema_installation.py). |
| AC-004–AC-005 | Missing or invalid ZIP directories produce a resource-directory diagnostic before ticket access and allow a retry after restoration. Use `test_unavailable_zip_directory_precedes_ticket_reads` in the [installation tests](../../../../../tests/test_schema_installation.py). |

Two confirmed failures still block **AC-003**.

- **Mixed-case scheme (C1-A4-001).** A local reference with `HtTpS://`
  fails preflight where the equivalent lowercase spelling resolves. Council A
  also reproduced a validation error through both APIs and the CLI with a
  modified schema inventory, affecting AC-004 and AC-005 in that fixture.
  [Reproduction and scope](synthesis.json)
- **Explicit empty file authority (C2-A4-001, C3-A4-001).** With a
  `file://remote.invalid/` base, an explicit empty authority in `file:///…`
  or `///…` can select a named-authority neighbor during validation or fail
  preflight. [Reproduction and scope](synthesis.json)

The [approved plan](../../../plan.md) exhausted its automatic retries at
attempt 3. The single owner-authorized manual rework documented in the
[implementation handoff](../../../implement/attempt/4/summary.json) is now
complete. The draft stays open with code rework and final classification
paused. Independent V-005 across editable, wheel and sdist installations
remains pending, along with hosted Ubuntu 26.04 cold-cache CI, the human
review artifact and merge approval.

The owner can return to planning to revise or narrow the registry contract,
or authorize a bounded fix for both failures under the current criteria.
For a bounded fix, require red/green conformance probes for both reference
keywords and separate and embedded resources. Probe both discovery/preflight
and evaluation, with local resource identity preserved and network access
disabled. Refresh affected reviews before classification. The owner can
also defer with both findings recorded.

# Offline v1 contract examples

Each named stage in [cases.json](cases.json) lists directories to overlay in
file order. A later file at the same path replaces that path in the snapshot.
Paths inside the overlays match artifact locations within a ticket. References
with `repository` scope and a commit illustrate external pinned inputs.
References with `ticket` scope and a SHA-256 digest pin supplied fixture
bytes independently of the ticket directory's location.

| Stage | Expected result |
| --- | --- |
| `planning-only` | An approved draft with all six planning artifacts and no issue number or downstream results. `schemaVersion` is 1 and `workflowVersion` is 3. |
| `published-and-renamed` | Publication binds issue 42 to the approved draft and plan revision 1. The title edit preserves identity, decisions and the `tickets/042-structured-handoff/` directory. |
| `independent` | The implementation and self-review link back to the planned tasks and checks. An independent approval applies to the reviewed revision. CI and human merge approval remain pending. |
| `independent-published` | A fresh classification pins the new passing CI result and leaves the first assessment intact. A pull request is published and the human merge decision remains pending. |
| `explicit-merge-approval` | A later explicit merge decision applies to the current source and adds a history entry. The research and plan approvals remain intact. |
| `council-frozen` | An alternate approved draft and publication take the council route. Three council reports and a required portability report cite the frozen brief. Synthesis preserves missing CI, an unverified criterion, dissent and an open resolution. |
| `council-events-added` | The same synthesis bytes retain pending CI while a later CI record reports success. The classification records an outstanding council approval. The reported pull request and review brief leave human approval pending. |
| `plan-edited` | An amended revision 2 plan has its own human decision. The issue binding and attempt 1 continue to cite the authorized revision 1 bytes. |
| `review-retried` | Implementation and the new review brief for attempt 2 cite revision 2 and its reviewed source. Earlier records remain present and byte-identical. |

Structural failures in the manifest specify a positive file, a field, an
optional parent path and the expected JSON Schema keyword. An absent
`replacement` means remove the field. The offline harness checks each
positive and each structural mutation. Semantic failures specify a stage,
path and a mutation using JSON Pointer for field-level changes. Each entry
states the violated relationship and expected outcome for manual inspection
and the later semantic validator.

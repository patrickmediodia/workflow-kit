# M3-2.75 research approval · revision 1

The product owner's decision was recorded at 2026-12-17T15:43:51Z.

> I approve the M3-2.75 research direction as recommended. Record the
> approval and start the next ready planning steps using the updated
> AGENTS.md. Verify the workers’ settings.

The [decision](ticket.json) pins the original [brief](plan/research.md)
and [structured research](plan/research.json) by SHA-256. It resolves
the three questions in the preserved brief.

1. Keep unnumbered drafts flat until publication. Choose a stable primary
   directory under `tickets/` from `workflow`, `engine` and `tooling`.
   Use labels for secondary domains and work type.
2. Provide a standalone offline lookup that prints the repository-relative
   ticket path for an issue number across flat and grouped directories.
3. Publish a reviewed move map. Only a missing legacy repository path
   pinned by SHA-256 in the working tree can use a unique mapped file
   inside the repository with the same digest. Resolve commit pins in
   their original commits.

User stories and technical exploration may proceed independently. Plan
approval and publication remain pending. The host verified OpenAI
`gpt-6.3-astra` at medium reasoning effort for the recording worker.

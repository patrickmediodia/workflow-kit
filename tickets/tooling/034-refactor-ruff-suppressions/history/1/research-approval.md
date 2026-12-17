# Research approval for issue #34

On 2026-12-17 the product owner replied “Go for it” to the request to
approve the [research direction](plan/research.md). This resolves the
pending decision in the original handoff, preserved with SHA-256
`54e01c8df7162dc1a936b2dca1d9b1a983c316447bd9403a26c59ce2b350dbf9`.

Remove all 41 temporary TODOs and their 51 rule suppressions while
preserving behaviour. Verify affected success and failure paths, both
Ruff lint passes, formatting, strict type checking and pytest. Obtain an
independent review. The product owner still needs to approve the plan
before implementation and decide separately on merging.

The host verified OpenAI `gpt-6.3-astra` at medium reasoning effort for
the separate research discovery, research handoff and decision recording
workers. The [readiness state](readiness.json) uses the
[example workflow](../../examples/workflow.yaml) for planning.

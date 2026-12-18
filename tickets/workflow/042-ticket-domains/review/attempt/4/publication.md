# Review publication · revision 4, attempt 4

Verified worker: OpenAI `gpt-6.2-sol`, low, session
`01a28709-4127-79a1-84ab-bf69d10652df`.

- [Draft PR #43](https://github.com/patrickmediodia/workflow-kit/pull/43)
  was open, draft and targeting exact canonical main
  `602fbf74b5473132da468b89ccc28b386724b750` when the link was verified.
- The exact reviewed source `ceaa457f616c4815fee70047b7f0a32ae9c9d592`
  was the remote PR head before the evidence-only publication push.
- Actual PR evidence head observed at link verification:
  `d6ad985b95d6bb14a7d3f9613f0fa4afa73e1998`. GitHub returned the
  immutable review artifact and the PR body contained its link:
  [review.md](https://github.com/patrickmediodia/workflow-kit/blob/d6ad985b95d6bb14a7d3f9613f0fa4afa73e1998/tickets/workflow/042-ticket-domains/review.md).
- The v1 publication `headCommit` binds to the reviewed source. The
  literal PR head advances again when this record and ticket state are
  pushed. Final checks apply to that later exact head and must pass before
  human merge approval. [Reviewed-source hosted checks](../../../implement/attempt/4/hosted-ci.md)
  record all five passing jobs, including native Windows.
- GitHub repository settings allow merge commits. The approved source
  of the move map is `99dba52a95ed27e10c46e6d3038a7f7010fbaeba`.
  Actual canonical fresh-clone retention verification remains required
  after a separately approved merge commit. See the [approved procedure](../../../plan.md#verify-the-published-history-after-merge).

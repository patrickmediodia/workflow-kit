# Ticket directory move

At the product owner's direction, [draft PR #33](https://github.com/patrickmediodia/workflow-kit/pull/33)
moves issue #31 from `tickets/031-m325a-schema-installation/` to
`tickets/031-schema-installation/`. The [approved plan](plan.md) and all existing
evidence retain their original bytes and their paths within the ticket.

The [pre-move ticket tree](https://github.com/patrickmediodia/workflow-kit/tree/be3ed1a94db24f18c097e060baca5b99badb6013/tickets/031-m325a-schema-installation)
contains the frozen implementation and evidence for attempt 4. To reproduce
historical commands or resolve old paths, use the commit cited by the evidence
and the path recorded there. For example, read the original review brief with:

```sh
frozen=be3ed1a94db24f18c097e060baca5b99badb6013
git show "$frozen:tickets/031-m325a-schema-installation/review/attempt/4/brief.md"
```

# M3-2.75 technical exploration · revision 4

The [previous exploration](../history/3/plan/technical-exploration.md)
covers the inventory and retention checks. The cutover used flat source
`99dba52a95ed27e10c46e6d3038a7f7010fbaeba`. The #42 row in
[the map](../../../moves.json) has no pins. Changing its destination
basename violates the parser's equality check and invalidates the map
used by #38 and #40. Keep the row intact. The live companion link in
[workflow navigation](../../../../docs/workflow.md#find-files-from-before-the-directory-move)
needs the shorter path and an explicit explanation of the second move.

Current v1 validation checks the basename against slug and issue.directory.
Git ticket references identify the stable ID in each commit. Retain the
historical metadata in Git and prove both layouts in V-013. Preserve
attempt 3 as the cutover inventory and record the delta independently.

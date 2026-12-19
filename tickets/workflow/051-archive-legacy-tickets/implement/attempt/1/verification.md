# Implementation verification · #51

**Source** `c0a8e0576464d1312676f02304bb27a75de968c3` against remote main
`73042aef4675454368b4b972f93349673bcc8d3f`.

- **V-001 PASS.** [Independent verification before removal](pre-removal-verification.md)
  compared all six attempts and closure, approval, deployment and checks.
  That record is pinned at `ac4f6f35abf123643ca95b120b75b1141d8faec7`.
  The summary digest is unchanged. The approved exception covers the
  absent separate historical merge approval.
- **V-002 PASS.** Exact deletion commit removes only the ten approved reports.
  The base-to-source diff adds the #31 summary and #51 records and removes
  those reports. All 60 other original #31 files match main by bytes. No
  live Markdown link targets the removed paths. Recovered all ten files in
  a temporary directory with `git show` from the reachable main pin. All
  126,620 bytes agree with the pre-removal commit and retained synthesis
  hashes. Scratch checks rejected altered bytes, a missing report, the wrong
  pin and a stale summary. Scratch files were removed after checks.

## Locked local checks

Linux x86-64, Python 3.14.10, uv 0.13.6. Each command exited 0 in order.

| Command | Result |
| --- | --- |
| `uv run --locked ruff format --check .` | 227 files formatted |
| `uv run --locked ruff check .` | Pass |
| `uv run --locked ruff check --config lint.preview=true --select PLR1702 .` | Pass |
| `uv run --locked python scripts/check_types.py` | 37 source files passed |
| `uv build --wheel --python 3.14` | Wheel built before pytest |
| `uv run --locked pytest` | 628 passed, 1 Windows-only skip in 72.25s |
| `uv run --locked workflow validate tickets/workflow/051-archive-legacy-tickets` | Silent success |

Hosted Linux and Windows checks and human cleanup approval remain pending.

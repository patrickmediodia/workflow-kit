# Hosted checks · Revision 3, implementation attempt 3

The host confirmed all five jobs passed on candidate
`e6ba1dae6edcca4cbee669ecaf2dd9e31bc46b8a`, against canonically verified main
`602fbf74b5473132da468b89ccc28b386724b750`.
[Checks run 50202667339](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339)

| Required verification | Result |
| --- | --- |
| Ruff format | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339/job/154827539010) |
| Ruff lint, including nesting | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339/job/154827538895) |
| Strict mypy | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339/job/154827538940) |
| Pytest with isolated build cache primed | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339/job/154827538490) |
| Native Windows filesystem and wheel | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50202667339/job/154827538960) |

The Windows Server 2025 job installed the wheel into the locked environment
and exercised native NTFS lookup and pin reads. The hosted run covers the
exact source submitted for the revision 3 implementation review.

# Hosted checks · Revision 2, implementation attempt 2

All five jobs passed for
`69767ad95f36c24740af91a4d970a02946018604`, reviewed against base
`2558e06b2d4a8d0e3fa50e85afd547a025c3cfd9`.
[Checks run 50117572331](https://github.com/patrickmediodia/workflow-kit/actions/runs/50117572331)

| Required verification | Result |
| --- | --- |
| Ruff format | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50117572331/job/154530789560) |
| Ruff lint, including nesting | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50117572331/job/154530789856) |
| Strict mypy | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50117572331/job/154530789561) |
| Pytest with the isolated wheel builder primed | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50117572331/job/154530789842) |
| Native Windows filesystem and wheel | [Passed](https://github.com/patrickmediodia/workflow-kit/actions/runs/50117572331/job/154530789139) |

The Windows Server 2025 job type-checked the native module, installed
the built wheel into the locked environment, and checked flat and
grouped lookup, Windows junctions, linked and non-file metadata, literal
pin precedence and absence, and mapped link and digest failures on NTFS.

The first attempt to run the new Windows job ended before checkout due
to a shortened action SHA. Commit `69767ad` uses the exact same pinned
checkout action as the other jobs.
[Earlier run 50117191596](https://github.com/patrickmediodia/workflow-kit/actions/runs/50117191596)

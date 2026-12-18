# Post-merge independent verification, PR #43 (issue #42)

Verification worker: OpenAI gpt-6.2-sol, low reasoning effort, session 01a28711-2703-7bd3-b0a9-08f1b77083b3, settings verified by host.

Canonical remote: git@github.com:patrickmediodia/workflow-kit.git
Fresh empty clone destination: /tmp/workflow-kit-m3275-postmerge.QxonriRI
Reviewed merge commit: 561e23cca21af5293d282e1a15d1feb349ff7202
Reviewed sourceCommit: 99dba52a95ed27e10c46e6d3038a7f7010fbaeba

- `mktemp -d /tmp/workflow-kit-m3275-postmerge.XXXXXXXX` exited 0 and created /tmp/workflow-kit-m3275-postmerge.QxonriRI.
- `git clone git@github.com:patrickmediodia/workflow-kit.git /tmp/workflow-kit-m3275-postmerge.QxonriRI` exited 0 after the confirmed merge.
- Ordinary full network clone from the canonical SSH remote; no local clone, references, object sharing, shallow/partial options, or subsequent fetch.
- `gh issue view 42 --repo patrickmediodia/workflow-kit --json number,state,url,title` exited 0 and returned issue 42, state CLOSED, https://github.com/patrickmediodia/workflow-kit/issues/42.

## Commands in fresh clone

- `git remote get-url origin` exited 0; output `git@github.com:patrickmediodia/workflow-kit.git`.
- PASS — origin matches the canonical remote
- `git rev-parse --is-shallow-repository` exited 0; output `false`.
- PASS — repository is not shallow
- `git config --local --list` exited 0; output `core.repositoryformatversion=0
core.filemode=true
core.bare=false
core.logallrefupdates=true
remote.origin.url=git@github.com:patrickmediodia/workflow-kit.git
remote.origin.fetch=+refs/heads/*:refs/remotes/origin/*
branch.main.remote=origin
branch.main.merge=refs/heads/main`.
- PASS — clone configuration has no promisor or partial-clone setting
- PASS — fresh object database has no alternates
- `git rev-parse origin/main` exited 0; output `561e23cca21af5293d282e1a15d1feb349ff7202`.

Fresh origin/main tip: 561e23cca21af5293d282e1a15d1feb349ff7202

- `git merge-base --is-ancestor 561e23cca21af5293d282e1a15d1feb349ff7202 origin/main` exited 0.
- PASS — confirmed merge is reachable on origin/main
- `git show -s --format=%P 561e23cca21af5293d282e1a15d1feb349ff7202` exited 0; output `602fbf74b5473132da468b89ccc28b386724b750 bddcea9c52ef56db3c0e9300a0e83ab1729be62c`.
- PASS — merge parents match confirmed prior main and approved PR head (602fbf74b5473132da468b89ccc28b386724b750 bddcea9c52ef56db3c0e9300a0e83ab1729be62c)
- `git show 561e23cca21af5293d282e1a15d1feb349ff7202:tickets/moves.json` exited 0; extracted 3240 bytes.
- PASS — map sourceCommit is exact reviewed ID; actual 99dba52a95ed27e10c46e6d3038a7f7010fbaeba
- `git merge-base --is-ancestor 99dba52a95ed27e10c46e6d3038a7f7010fbaeba origin/main` exited 0.
- PASS — exact sourceCommit is reachable on origin/main
- PASS — map includes all and only the exact two approved flat pins: [('tickets/038-m3-2-5b-ticket-validation/review/attempt/1/human-overview.md', '14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb'), ('tickets/040-review-overview-skill/review/attempt/3/human-overview.md', '2d53721797738bf7abacf586ef78d9549afb8ee35b53fd5ba2b913017011a500')]
- `git show 99dba52a95ed27e10c46e6d3038a7f7010fbaeba:tickets/038-m3-2-5b-ticket-validation/review/attempt/1/human-overview.md` exited 0; extracted 1512 bytes.
- PASS — original pin tickets/038-m3-2-5b-ticket-validation/review/attempt/1/human-overview.md; expected `14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb`; actual `14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb`
- `git show 99dba52a95ed27e10c46e6d3038a7f7010fbaeba:tickets/040-review-overview-skill/review/attempt/3/human-overview.md` exited 0; extracted 2289 bytes.
- PASS — original pin tickets/040-review-overview-skill/review/attempt/3/human-overview.md; expected `2d53721797738bf7abacf586ef78d9549afb8ee35b53fd5ba2b913017011a500`; actual `2d53721797738bf7abacf586ef78d9549afb8ee35b53fd5ba2b913017011a500`
- `git ls-tree -r --name-only 561e23cca21af5293d282e1a15d1feb349ff7202 tickets` exited 0; inspected 501 paths; #42 ticket metadata path(s) ['tickets/workflow/042-ticket-domains/ticket.json'].
- PASS — merged tree contains new canonical slug tickets/workflow/042-ticket-domains/ticket.json
- PASS — merged tree has no old #42 ticket root
- `git cat-file -e 561e23cca21af5293d282e1a15d1feb349ff7202:tickets/workflow/042-ticket-domains/ticket.json` exited 0.

## Result

PASS — All required post-merge verification checks passed.

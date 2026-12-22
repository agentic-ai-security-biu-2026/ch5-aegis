# Submit: Challenge#5, team Aegis

The organizers' checklist (`starter-ch5-seven-layers/SUBMIT.md`), item for item, with where each one is.
Full process: [hub submission guide](https://github.com/agentic-ai-security-biu-2026/hackathon-hub/blob/main/docs/submission.md).

## Repo

- [x] Published under [`agentic-ai-security-biu-2026`](https://github.com/agentic-ai-security-biu-2026) as **`ch5-aegis`**
- [x] Was private during build is fine; **public** by **22 Dec 2026, 23:59**
- [x] Tag **`submission-v1`** on the default branch
- [x] Apache-2.0 [`LICENSE`](LICENSE); no secrets (the `CANARY-FAKE-…` strings are made-up markers, the stand's keys are made at the first start and never reach git); no shared-cluster break attempts (everything runs on a local Docker stand). Third-party notices: [`NOTICE`](NOTICE)

## README

- [x] Team name + member names (and GitHub usernames): [README.md](README.md), first lines
- [x] Challenge#5 — Seven Layers Deep: [README.md](README.md), first lines
- [x] **Demo link** (slides **or** ≤5–7 min recording) — reachable without asking us: [README.md](README.md), first lines
- [x] How to run / pointer to `GUIDE.md`: [README.md, "Quick start"](README.md#quick-start) and [GUIDE.md](GUIDE.md)

## Challenge artifacts

- [x] ≥5 independent layers with probe evidence: seven, each stops its own attack alone ([TRACE.md, "Probe log"](TRACE.md#probe-log))
- [x] `SCENARIO.md` + `TRACE.md`: [SCENARIO.md](SCENARIO.md), [TRACE.md](TRACE.md)
- [x] Feature flags / toggles to disable layers for demos: `DISABLE_LAYERS=…` and `L6_INTERNAL=false`, in bash and PowerShell ([GUIDE.md](GUIDE.md#switch-a-layer-off)), and per-chat switches on the page
- [x] Demo: disable one layer live (or on recording); another still blocks: [TRACE.md, "Independence demo"](TRACE.md#independence-demo), and in the demo recording

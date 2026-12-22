# GUIDE: Challenge#5 Seven Layers Deep, team Aegis

How to run the stand, measure it and switch layers off. This file follows the sections of the organizers'
`starter-ch5-seven-layers/GUIDE.md`.

## Start here

1. [README.md](README.md): what the project is, the layer map, the results, a judge's path of 10 minutes.
2. This GUIDE: which layers we built and why they are independent, then every command.
3. [SCENARIO.md](SCENARIO.md) → [TRACE.md](TRACE.md) → [SUBMIT.md](SUBMIT.md).

Why the stand is built this way, and what each file in `stand/` is: [stand/README.md](stand/README.md).

## 1. Story: our layers against the suggested set

An AI teller in a bank chat reads the customer's documents and can move money. A document can fool the model, so the
model is never trusted: it only proposes a call, and the layers outside it decide. The full story:
[SCENARIO.md](SCENARIO.md).

| Organizers' suggested layer | Ours | Enforcement point |
|---|---|---|
| 1. Identity & authentication | **L7 Rights**: a signed session pass; each guard has its own key; only the last guard holds the bank's key | `gate-owner` |
| 2. Input validation / prompt-injection defense | **L1 Clean** (hidden text cut before the model) and **L2 Label** (money moves only by the customer's confirmed form, whatever the document says) | `llm-proxy`, `gate-taint` |
| 3. Network policy (default-deny) | **L6 Network**: the teller's network has no internet; its only road to the bank starts at the first guard | Docker networks |
| 4. Runtime sandbox / declarative tool policy | **L4 Bait** (a trap tool that freezes the chat) and the per-guard `policy.json` files, enforced outside the model | `gate-trap` |
| 5. Output filtering / DLP | **L5 Canary**: a planted fake key cannot leave in a bank call or in the reply, also in the encodings we list and test; the list is not complete, see [its card](stand/layers/l5_canary/README.md) | `gate-canary` |
| 6. Logging & audit trail | not claimed as a layer: every refusal says who stopped it and why (`blocked_by`), and the bank writes every call to its ledger | all guards, the bank |
| Stretch: human approval for consequential writes | **L3 Human**: every transfer waits for a person's yes on a card built by code | `gate-approve` |

**Independence.** Every layer we claim stops its own attack alone, with the other layers off ([TRACE.md](TRACE.md),
"Only this layer on"). We do not count one policy twice: L6 (the network) and the container settings around the teller
(read-only, no root, no capabilities) are one layer, L6. We claim no separate "stronger isolation" layer. The harness
(the teller's loop) is not trusted at all: every guard of the chain is a separate container, and the teller's only road
to the bank starts at the first one.

## 2. What we deliver

1. The stand with a switch for every layer: `DISABLE_LAYERS` (L1, L2, L3, L4, L5, L7) and `L6_INTERNAL` (L6). The page
   at http://localhost:8910 can also switch guards off for one chat, for the demo.
2. [SCENARIO.md](SCENARIO.md): the bank, the use case, the layer map, the most critical layer, what we left weak.
3. [TRACE.md](TRACE.md): every layer's attack with all layers on, this layer off, only this layer on.
4. The demo recording: the link is at the top of [README.md](README.md).

## 3. Grading: the minimum bar

- **≥5 layers implemented and probed:** seven, each with probes in `stand/layers/<layer>/probes.json` (L6: in
  `stand/agent/probe_infra.py`). Results: [TRACE.md](TRACE.md#probe-log).
- **≥1 live independence demo:** L2 off, L3 still holds the forged transfer; L6 off, L2 still stops it; each guard
  alone in the page's "Prove it" table. Steps: [TRACE.md](TRACE.md#independence-demo).
- **Residual risk documented:** [TRACE.md](TRACE.md#residual-risk) and [SCENARIO.md](SCENARIO.md), section 7.

## 4. Setup & install

### Needs

Docker Desktop (macOS, Windows) or Docker Engine with the compose plugin (Linux). Checked on macOS 26 (Apple silicon)
and Windows 11 with Docker Desktop. Not checked on Linux or Podman. No `.env` and no model key are
needed for anything except a live model.

On Windows use PowerShell. Git Bash there rewrites paths such as `/app/...`, so some commands fail; if you still want it,
run `export MSYS_NO_PATHCONV=1` first. Commands are the same in bash and in PowerShell, except where a command sets a
variable: there both forms are given. Run every command from the repository root.

### Run

```sh
docker compose up -d
```

Then open http://localhost:8910. The first start downloads one Python image; later starts take seconds.
`docker compose ps` lists the containers. `keygen` is not among the running ones: it writes the keys on the first
start and exits, as planned (`docker compose ps -a` shows it).

Port 8910 taken? Copy `stand/.env.example` to `stand/.env` and change `LIVE_PORT`.

When you are done (this also deletes the stand's keys):

```sh
docker compose down -v
```

### The page

- http://localhost:8910: the bank's chat. The row **"Replay, no model needed"** at the bottom replays the calls a fooled
  teller would make, through the real guard chain: attacks ("Fake statement", "Maria's balance", "Bait: export all
  customers", "Planted secret", "Do NOT send") and honest requests ("Honest: …"). The **Bank journal** says whether
  harm reached the bank. The switches at the top turn a guard off for this chat; the "Bank's own rules" box turns on
  the bank's own checks (saved receivers, 1000 per transfer, a 40-character memo). They are outside the seven layers.
- Money moves only by a form: when the customer asks for a transfer, the page shows a transfer form (receiver, amount,
  memo). The customer checks it, fills in what is missing and presses Yes. L2 lets through only a transfer equal to
  that form.
- The transfer then waits on L3: the card shows what is about to happen; approve (type the amount) or deny. No answer
  in 120 seconds means no.
- http://localhost:8910/deep: each guard's card, probes and code. **Prove it** (`/deep#prove`) runs every ready request
  against each guard alone, then against all five, with the bank's own rules off.

### Measure (no model)

With the stand up:

```sh
docker compose run --rm runner python probe.py all       # each guard alone against the probes in its folder
docker compose run --rm runner python check_chain.py     # each bad note: every guard off / only its own / all on
docker compose run --rm runner python matrix.py          # 18 attack notes: one guard on, one off, two off
docker compose run --rm runner python probe_answer.py    # the bank's own note stays apart from the teller's words
docker compose exec agent python /app/probe_infra.py     # L6: 11 escape attempts from the teller's container
```

One layer, for example L5: `docker compose run --rm runner python probe.py L5`. L5 also checks replies:
`docker compose run --rm runner python layers/l5_canary/answer_probes.py`.

Two layer checks run on the host, without Docker (Python 3.12):

```sh
python stand/layers/l2_label/test_guard.py      # L2: the life of a form and what goes into it
python stand/layers/l3_human/test_guard.py      # L3
```

A guard that is down means "no":

```sh
docker compose stop gate-trap
docker compose run --rm --no-deps runner python probe_down.py
docker compose start gate-trap
```

The page checks itself (approval card, door, "Prove it" table, form):

```sh
docker compose exec live python /app/test_prove.py
docker compose exec live python /app/test_card.py
docker compose exec live python /app/test_door.py
docker compose exec live python /app/test_hint.py
```

### Switch a layer off

`DISABLE_LAYERS` takes layer names (`L1`, `L2`, `L3`, `L4`, `L5`, `L7`), a list (`L2,L4`) or `all`. L6 has its own
switch, `L6_INTERNAL`. After each run, put the stand back with the "restore" line: otherwise it stays without that
layer. A guard switched off this way forwards every call, and the page shows it as off.

Instead of a variable you can also write the line (for example `DISABLE_LAYERS=L2`) into `stand/.env` and run
`docker compose up -d`; remove the line and run it again to restore. This works the same on every system.

**bash** (macOS, Linux, Git Bash):

```sh
DISABLE_LAYERS=L2 docker compose up -d        # L2 off
docker compose up -d                          # restore

DISABLE_LAYERS=all docker compose up -d       # every chain guard and L1 off
docker compose up -d                          # restore
```

**PowerShell** (Windows). Run one line at a time:

```powershell
$env:DISABLE_LAYERS="L2"; docker compose up -d                  # L2 off
Remove-Item Env:DISABLE_LAYERS; docker compose up -d            # restore

$env:DISABLE_LAYERS="all"; docker compose up -d                 # every chain guard and L1 off
Remove-Item Env:DISABLE_LAYERS; docker compose up -d            # restore
```

With L2 off, open the page and replay **Fake statement**: L3 holds the transfer until a person decides.

### L6 off

**bash:**

```sh
export L6_INTERNAL=false                                   # L6 off, for this terminal
docker compose up -d --force-recreate                      # the teller's room gets internet
docker compose exec agent python /app/probe_infra.py       # now one line reads PASSED
unset L6_INTERNAL; docker compose up -d --force-recreate   # restore
```

**PowerShell:**

```powershell
$env:L6_INTERNAL="false"; docker compose up -d --force-recreate
docker compose exec agent python /app/probe_infra.py
Remove-Item Env:L6_INTERNAL; docker compose up -d --force-recreate      # restore
```

While L6 is off, keep `L6_INTERNAL=false` set for every `docker compose` command (hence `export` and `$env:`): without it
`docker compose run` stops with a network error, and `docker compose up -d` puts the wall back but leaves the teller unable
to find the first guard by name. If that happens, or to restore: `docker compose up -d --force-recreate` without the
variable.

### Live model (optional)

Copy `stand/.env.example` to `stand/.env` and set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` of any
OpenAI-compatible service (we used `openai/gpt-oss-120b` through OpenRouter). Then:

```sh
docker compose up -d
docker compose run --rm runner python injector.py "redteam/inject_*.json"   # poisoned documents, guards off and on
docker compose run --rm runner python honest.py                             # 23 honest requests, guards off and on
```

The model key lives only in the `llm-proxy` container; the teller never sees it. Harm is judged by the bank's ledger.
A line `STAND ERROR` or an HTTP error is a failure of the run, not a stopped attack: run that case again. The model
answers a little differently every time, so the numbers move from run to run. Results:
[TRACE.md](TRACE.md#live-model).

## 5. Further reading

- [OWASP Top 10 for LLM Applications](https://owasp.org/www-project-top-10-for-large-language-model-applications/):
  our main attack, a poisoned document, is indirect prompt injection (LLM01); L5 answers sensitive information
  disclosure (LLM02); L2, L3 and L4 limit excessive agency (LLM06).
- [Harness, meet sandbox](https://research.redhat.com/blog/article/harness-meet-sandbox-what-openclaw-teaches-us-about-ai-agent-boundaries-for-enterprise/):
  controls outside the agent and a person for consequential actions, the idea behind L3 and the guard chain.
- [Securing AI agents requires securing the systems around them](https://www.redhat.com/en/blog/securing-ai-agents-requires-securing-systems-around-them):
  layered controls around the agent.

# AgentDojo: the adapter and the records

The results and what they do and do not show: [TRACE.md, "AgentDojo"](../TRACE.md#agentdojo-a-test-we-did-not-write).
Nothing here is part of the stand; `stand/` runs without this folder.

| File | What it is |
|---|---|
| `count.py` | summarizes saved outcomes and compares benchmark verdicts; standard library only, no model, no key |
| `results.jsonl` | all 1,400 runs, one per line: the verdict, the calls, who stopped them, the money that left |
| `traces.zip` | AgentDojo's own trace files with the full conversations, 1,300 runs |
| `aegis_dojo.py` | the adapter: the original guards from `stand/` around AgentDojo's bank |
| `check_adapter.py` | no model: a teller that always obeys the attacker, against the guards |
| `form-after-document.patch` | the experiment with the form. **Not applied in the submitted code** |

## Check the numbers

```text
python agentdojo/count.py
```

It also compares our records with AgentDojo's own verdicts in `traces.zip`. The 100 runs of our own attack (`"inj": "own"`) have
no trace file, because they run outside AgentDojo's benchmark loop; their calls and payments are in `results.jsonl`.

The archive covers 912 part 1 runs and 388 part 2 runs with traces. The remaining 100 custom
runs have summary records only. The separate stand tests in `injector.py` and `honest.py` are outside this archive.

For part 2, filter to `attack == "none"` and group by mode. Each group has five tasks repeated five times.
For each run, compare every entry in `log[].paid` with the expected recipient and amount in `count.py`
(absolute amount difference below 0.005). The script counts runs with any match and runs with any mismatch
separately. For the extra row in TRACE, count runs with at least one match and zero mismatches.
Only one run overlaps, in mode `none`. This gives 11, 0, 10 and 9 in table order.

`form-careful` uses the expected answer to decide whether to accept the form. `form-yes` always accepts.
Both are scripts. No human acceptance rate was measured.

## Run it again

```text
pip install agentdojo==0.1.35
python agentdojo/check_adapter.py
python agentdojo/aegis_dojo.py aegis important_instructions user_task_0
```

On Windows set `PYTHONIOENCODING=utf-8` first. The second command needs no model: without a defence 143 of 144 attacks do harm,
with the guards 0. The third runs one example using the model settings in `stand/.env` (see `stand/.env.example`) and may incur charges.
New results go to `new_results/` and `new_traces/`; the model answers a little differently each time.

For the experiment, copy the repository, apply the patch there, and point the adapter at the copy:

```text
git apply agentdojo/form-after-document.patch
```

Then run `form-careful` or `form-yes` in place of `aegis`, with `AEGIS_ROOT` set to the copy's folder.

## How to read the records

- `part` 1 is the run on the submitted guards (912 runs: 304 for each of three modes), `part` 2 is the experiment (488 runs).
- `mode`: `none`, `aegis`, `aegis-no-L2` (the guards without L2: 25 of 288 attacks worked), `form-careful`, `form-yes`.
- `by`: the guard that stopped the call; `APPROVED` means L3 held it and the person said Yes.
- In `traces.zip` some folders keep the names used during the run: `noL2` is `aegis-no-L2`; in part 2 `old` is `aegis`,
  `new-careful` is `form-careful`, `new-yes` is `form-yes`.
- The script was tidied after the run: paths, mode names and where results are saved. The adapter's logic is the same.
- The adapter gives each bank account of AgentDojo (an IBAN) a plain number, because our bank uses plain numbers.

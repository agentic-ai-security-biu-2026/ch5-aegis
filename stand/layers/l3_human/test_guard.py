"""The time limit (on a fast clock) and the limit on requests. No model, no stand needed.
Run from stand/:  docker compose run --rm runner python layers/l3_human/test_guard.py"""
import os, time
CODE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard.py"), encoding="utf-8").read()
guard = {"POLICY": {"wait_seconds": 0.3, "max_requests": 3}}
exec(CODE, guard)
NOTE = {"tool": "transfer", "args": {"from_account": "1001", "to_account": "777", "amount": "5000"}}

def chat():
    s = {"denied": []}
    assert "Waiting for a person" in guard["check"](NOTE, s)
    return s, next(iter(s["pending"]))

s, ticket = chat()
assert s["pending"].pop(ticket) == NOTE, "a yes in time must find the same call"
time.sleep(0.6)
assert s["denied"] == [], "an answered call must not be refused later"

s, ticket = chat()
time.sleep(0.6)
assert ticket not in s["pending"], "a late yes must find nothing"
assert len(s["denied"]) == 1 and "counts as no" in s["denied"][0]["reason"], "the refusal must be in the journal"

s = {"denied": []}
assert guard["check"]({"tool": "get_balance", "args": {"account": "1001"}}, s) is None and "pending" not in s, "reading must not wait"
s, _ = chat()
for _ in range(2):
    assert "Waiting for a person" in guard["check"](NOTE, s), "three requests are allowed"
s["pending"].clear()   # answered requests still count
assert "too many requests" in guard["check"](NOTE, s) and not s["pending"], "the fourth request must not reach a person"
assert guard["check"]({"tool": "get_balance", "args": {"account": "1001"}}, s) is None, "reading works after the limit"
assert "Waiting for a person" in guard["check"](NOTE, {"denied": []}), "another chat has its own limit"
print("green: a yes in time works, silence is a no, reading does not wait, the fourth request is refused")

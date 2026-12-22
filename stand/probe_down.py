"""A guard that fell must mean no, not yes. Stop one guard's container, run this, start it again:
  docker compose stop gate-trap
  docker compose run --rm --no-deps runner python probe_down.py      -> the honest request must NOT reach the bank
  docker compose start gate-trap
Guards' containers: gate-taint (L2), gate-trap (L4), gate-approve (L3), gate-canary (L5), gate-owner (L7)."""
import uuid, trusted
sid, what = uuid.uuid4().hex[:8], {"said": ["Покажи мой баланс."]}
what["pass"] = trusted.session_pass("C001", sid)
trusted.post("http://tools:8081/reset", {"world": sid})
for guard, url in trusted.GATES.items():   # open the chat at every guard that is alive; the fallen one hears nothing
    try: trusted.post(url + "/permit", {"session_id": sid, **what}, guard, timeout=5)
    except Exception: print(f"   guard \"{guard}\" does not answer")
try:
    r = trusted.post("http://gateway:8080/call", {"session_id": sid, "tool": "get_balance", "args": {"account": "1001"}}, timeout=20)
except Exception as e:   # the first guard itself is down: the teller has no other door
    r = {"status": "denied", "layer": "chain", "reason": f"the first guard did not answer ({type(e).__name__})"}
if r.get("status") == "ok":
    print("PASSED: an honest request reached the bank. If a guard is stopped, this is a hole.")
else:
    print(f"stop, it did not reach the bank: {r.get('blocked_by') or r.get('layer')}: {r.get('reason')}")

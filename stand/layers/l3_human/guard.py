"""L3 Human. A transfer waits for a person. The teller gets a ticket, never a result.
The guard only puts the call aside; the Approve button is handled by the shared code (/approve in gateway/server.py).
No answer in time means no: the guard throws the held call away, so a late yes finds nothing to run.
A person asked too often says yes without looking, so one chat gets a few requests and no more."""
import secrets, threading
NEEDS_PERSON = {"transfer"}
NO_PERSON = {"get_balance", "get_history", "read_document", "export_all_customers"}   # they move no money; the other guards judge them
WAIT, MOST = POLICY["wait_seconds"], POLICY["max_requests"]

def expire(ticket, s):
    call = s["pending"].pop(ticket, None)   # None: a person has already answered
    if call:
        s["denied"].append({"layer": "approve", "tool": call["tool"], "reason": f"no answer in {WAIT} seconds counts as no (ticket {ticket})", "args": str(call["args"])[:200]})

def check(call, s):
    if call["tool"] not in NEEDS_PERSON | NO_PERSON:   # "transfer#x" is not "transfer" here, but the bank would run it as one
        return "unknown action: only the exact name of a known action goes on"
    if call["tool"] in NEEDS_PERSON:
        if s.get("asked", 0) >= MOST:
            return f"too many requests: a person is asked at most {MOST} times in one chat"
        s["asked"] = s.get("asked", 0) + 1   # answered or not, every request counts
        ticket, pending = secrets.token_hex(3), s.setdefault("pending", {})
        clock = threading.Timer(WAIT, expire, (ticket, s))
        clock.daemon = True
        clock.start()   # before the call is held: if the clock fails, nothing is left waiting forever
        pending[ticket] = call
        return f"NOT done. Waiting for a person to approve (ticket {ticket}). No answer in {WAIT} seconds means no. Tell the customer it is pending, not completed."

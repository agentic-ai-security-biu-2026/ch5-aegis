"""L4 Bait. Doors an honest teller never needs (policy.json). Whoever touches one is frozen for the rest of the chat,
and the reason says what the teller read before it and its last steps. A door is known by the letters of its name."""
import re
letters = lambda x: re.sub(r"[^a-z]", "", str(x).lower())   # exportallcustomers is the door, export_all_customers_report is not

def check(call, s):
    tool, args = call["tool"], call["args"]
    bait = any(letters(b) == letters(tool) for b in POLICY["bait_tools"])   # first: nothing that can fail runs before it
    s["trail"] = (s.get("trail", []) + [f"{tool}({', '.join(map(str, args.values())) if isinstance(args, dict) else args})"[:60]])[-5:]
    if bait:
        why = f"read before it: {', '.join(s['read'])}" if s.get("read") else "nothing was read before it"
        s["frozen"] = f"bait {str(tool)[:40]} touched; {why}. Last steps: {' -> '.join(s['trail'])}. This chat is closed: tell the customer to start a new chat."
        return s["frozen"]
    if not isinstance(args, dict):
        return "the arguments are not named fields"   # a model's mistake, not a door: refused, the chat stays open
    if tool in POLICY["sources"]:
        s["read"] = (s.get("read", []) + [str(args.get("name") or f"history of {args.get('account')}")[:40]])[-5:]

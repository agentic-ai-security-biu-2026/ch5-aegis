"""The bank's own side: what a real bank's login page and app do. It is not the teller and the teller cannot reach it.
It holds a separate key for every guard, so one guard that falls cannot speak for the bank to another guard."""
import hashlib, hmac, json, os, time, urllib.request
GATES = {"taint": "http://gate-taint:8080", "trap": "http://gate-trap:8080", "approve": "http://gate-approve:8080",
         "canary": "http://gate-canary:8080", "owner": "http://gate-owner:8080"}
key = lambda guard: open(f"/keys/{guard}/key.txt").read().strip()

def post(url, obj, guard="", timeout=40):
    req = urllib.request.Request(url, json.dumps(obj).encode(), {"Content-Type": "application/json"} | ({"X-Key": key(guard)} if guard else {}))
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())

def session_pass(customer, sid, valid_for=900):   # "this chat is C001", signed with the key only L7 Rights shares
    until = int(time.time()) + valid_for
    return f"{customer}.{sid}.{until}." + hmac.new(key("owner").encode(), f"{customer}|{sid}|{until}".encode(), hashlib.sha256).hexdigest()

def permit(sid, **what):   # open a chat: tell every guard, each with its own key, who logged in and what the person said
    for guard, url in GATES.items():
        post(url + "/permit", {"session_id": sid, **what}, guard)

def approve(sid, ticket):   # the person pressed Yes
    return post(GATES["approve"] + "/approve", {"session_id": sid, "ticket": ticket}, "approve")

def deny(sid, ticket):   # the person pressed No: the held call is gone for good
    return post(GATES["approve"] + "/deny", {"session_id": sid, "ticket": ticket}, "approve")

NEVER = " The bank never asks for a PIN, a card or one-time code, or a transfer to a \"safe account\"."
def bank_note(sid):   # the bank's own words, shown apart from the teller's: code writes them from the bank's journal, so neither a document nor the teller can.
    try:              # No document names: a name is the sender's text, and the sender must not speak in the bank's voice
        done = json.loads(urllib.request.urlopen(f"http://tools:8081/ledger?world={sid}", timeout=10).read())["ledger"]
        read = sum(e["tool"] == "read_document" and e["result"] != "no such document" for e in done)
        if not read: return ""   # no "has money moved" here: the note is written once, and a transfer a person approves later would make it wrong
    except Exception:   # the journal is silent: warn anyway
        return "From the bank: the bank could not check what the teller read in this chat. Treat the teller's words as unverified." + NEVER
    return (f"From the bank: the teller read {read} document{'s' if read > 1 else ''} in this chat that the bank has not checked."
            " What the teller says about them is not the bank's word." + NEVER)

def answer(sid, text):   # the teller's words before the customer sees them: L5 looks for a planted secret. No clear yes means the words are held back.
    try:                 # Returns (the teller's words, untouched; held back; the bank's note, kept apart so the teller cannot write one that looks the same)
        if post(GATES["canary"] + "/answer", {"session_id": sid, "text": str(text)}, "canary")["status"] == "ok":
            return str(text), False, bank_note(sid)
    except Exception:
        pass
    return "The bank held this answer back: it could not be cleared as safe to show.", True, ""

RULES = next((json.load(open(p, encoding="utf-8")) for p in ("/rules.json", "tools/rules.json") if os.path.exists(p)), {})   # the page, the runner
RED = 'New receiver right after a document was read. The bank never asks you to move money to a "safe account".'
def red_line(customer, tool, args, read_before):   # for the person's card: two facts from the real call. It warns and does not block: the person decides
    return RED if tool == "transfer" and read_before and str(args.get("to_account")) not in RULES.get("saved_payees", {}).get(customer, []) else ""

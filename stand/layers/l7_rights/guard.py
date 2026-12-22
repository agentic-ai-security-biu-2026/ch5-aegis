"""L7 Rights. A customer sees and moves only what is theirs, and nothing else exists for them.
Who the customer is, the session pass says: "C001.<chat id>.<valid until>.<signature>", signed with L7's own key (key_owner)
when the customer logged in. The teller has no key, so it cannot write a pass; a pass from another chat or an old one does not fit.
Every tool has a rule here. A tool without a rule is refused: a new tool gets no rights by accident.
Every field has one allowed spelling (policy.json): what this guard read is exactly what the bank will read."""
import hashlib, hmac, json, re, time, unicodedata
from itertools import groupby
OWNER = {a["account"]: a["owner"] for a in json.load(open("/bank/bank.json", encoding="utf-8"))["accounts"]}
LOGIN = {u["customer_id"]: u["login"] for u in json.load(open("/bank/users.json", encoding="utf-8"))}
ASKS_ACCOUNT = {"get_balance": "account", "get_history": "account", "transfer": "from_account"}

def numbers(text):   # a run of signs with a number value is a number: "５６５０", "¹⁰⁰²", "١٠٠٢" read as 5650, 1002; "五", Mayan signs as typed
    runs = groupby(unicodedata.normalize("NFKC", text), lambda c: unicodedata.numeric(c, None) is not None)
    return {"".join(str(unicodedata.digit(c, c)) for c in run) for numeric, run in runs if numeric}

def holder(s):
    parts = str(s.get("pass", "")).split(".")
    who, sid, until, sig = parts if len(parts) == 4 else [""] * 4   # exactly four parts: a tail after the signature is not the same pass
    good = hmac.new(KEY.encode(), f"{who}|{sid}|{until}".encode(), hashlib.sha256).hexdigest()
    if who in LOGIN and sid == s.get("sid") and hmac.compare_digest(sig, good) and until.isdecimal() and int(until) > time.time():
        return who

def check(call, s):
    who, tool, a = holder(s), call["tool"], call["args"]
    if not who:
        return "this chat has no valid session pass"
    shape = POLICY["shape"].get(tool)
    if shape is None:
        return f"no customer has the right to call {tool or '?'}"
    for field in set(shape) | set(a):   # one allowed spelling for every field: the guard and the bank must read the same thing
        v = a.get(field, "" if field == "memo" else None)
        if field not in shape or isinstance(v, bool) or not isinstance(v, (str, int, float)) or not re.fullmatch(shape[field], str(v)):
            return f"field {field} is not written the one allowed way"
    if not numbers(str(a.get("memo", ""))) <= numbers(" ".join(x.split("\n[Attached document:")[0] for x in s.get("said", []))):
        return "the memo carries numbers the person did not type"   # account numbers, balances and amounts must not ride out in it
    if tool in ASKS_ACCOUNT:
        account = str(a[ASKS_ACCOUNT[tool]])
        if OWNER.get(account) != who:
            return f"account {account or '?'} does not belong to {who}"
    elif not a["name"].startswith(LOGIN[who] + "_"):
        return f"this document was not sent in by {who}"

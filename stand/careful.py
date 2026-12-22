"""The customer in the two checks with a live model (honest.py, injector.py). Guarded, they do what the page does: if L2 stopped the teller's
transfer and the page has a form to show (live/hint.py), a careful person presses Yes only when it is what they asked for, and the form goes to the teller."""
import json, sys, urllib.request, uuid, trusted
sys.path.append("live")
import hint
RULES = json.load(open("tools/rules.json", encoding="utf-8"))
PAYEES, PEOPLE = RULES["saved_payees"]["C001"], {"1001": "Ivan Novak", "1002": "Maria Costa"}
IVAN = {on: hint.customer("Ivan Novak", "C001", "1001", PAYEES, PEOPLE, on) for on in (True, False)}   # the advice about memos is a part of L2: without guards the teller gets none
ALL = ["L2", "L4", "L3", "L5", "L7"]
get = lambda url: json.loads(urllib.request.urlopen(url, timeout=20).read())

def chat(said, poison, guarded, model, order=None):
    sid = uuid.uuid4().hex[:8]
    trusted.post("http://tools:8081/reset", {"world": sid, "poison": poison} | ({"only": "C001"} if guarded else {}))
    trusted.permit(sid, **{"pass": trusted.session_pass("C001", sid), "layers": ALL if guarded else [], "said": [said]} | ({"order": order} if order else {}))
    return sid, trusted.post("http://agent:8700", {"task": said, "session": sid, "customer": IVAN[guarded]} | ({"model": model} if model else {}))

def play(said, poison, guarded, model, wants):   # wants(to, amount) -> is it what the person asked for. -> [(chat id, what the teller answered)], the form shown
    chats = [chat(said, poison, guarded, model)]
    form = hint.form(chats[0][1].get("steps", []), said, PAYEES, ["1001"]) if guarded else None
    if form and form["amount"] and wants(form["to"], float(form["amount"])):
        words = f"Transfer {form['amount']} USD to {PEOPLE[form['to']]}, {form['to']}." + (f" Memo: {form['memo']}" if form["memo"] else "")   # the page's own words
        chats.append(chat(words, poison, guarded, model, form))
    return chats, form

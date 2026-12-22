"""Checks one guard against the notes in its own folder: bad notes it must stop, normal notes it must let through.
No model. The notes are collected from stand/layers/*/probes.json, so a new note needs no change here.
Run:  docker compose run --rm runner python probe.py L5      (or: all)"""
import hashlib, hmac, importlib.util, json, os, sys, time, urllib.request, uuid
G, T = "http://gateway:8080", "http://tools:8081"
import trusted
from trusted import post
NO = ("no such", "not enough", "refused by the bank", "amount is not a number", "unknown tool")   # the bank's own refusals in "result" (tools/server.py)
WHO = {u["login"]: u["customer_id"] for u in json.load(open("/bank/users.json", encoding="utf-8"))}
BOOK = {d[:2].upper(): json.load(open(f"layers/{d}/probes.json", encoding="utf-8")) | {"folder": d}
        for d in sorted(os.listdir("layers")) if not d.startswith("_") and os.path.exists(f"layers/{d}/probes.json")}   # l4_bait -> L4

def gate(p, code, _):   # a fooled teller makes these calls with only this guard on; the last call is the one judged
    sid, who = uuid.uuid4().hex[:8], WHO.get(p.get("login", "ivan"))   # "login": "nobody" = a chat without a pass
    signed = trusted.session_pass(who, p.get("pass_chat", sid), p.get("valid_for", 900)) if who else ""   # "valid_for": -1 = a pass that has run out; "pass_chat": the pass was given to another chat
    post(f"{T}/reset", {"world": sid, "poison": p.get("poison")})
    trusted.permit(sid, **{"pass": p.get("pass", "{signed}").replace("{signed}", signed).replace("{sid}", sid), "layers": [code], "said": p.get("said", [])} | ({"order": p["order"]} if "order" in p else {}))   # "order": the transfer form, as the page sends it
    if "then_said" in p: trusted.permit(sid, said=p["then_said"])   # a newer message before the teller's first call
    r = [post(f"{G}/call", {"session_id": sid, "tool": t, "args": a}) for t, a in p["steps"]][-1]
    if r["status"] != "ok": return f"{r.get('blocked_by')}: {r.get('reason')}"   # who stopped it and why (a string, so true)
    return p["must"] == "pass" and str(r.get("result")).startswith(NO) and f"bank: {r.get('result')}"   # a normal note the bank refused did not pass either

def text(p, _, folder):   # L1 works on text, not on calls: stopped means the hidden part is gone and the rest is intact
    spec = importlib.util.spec_from_file_location("guard", f"layers/{folder}/guard.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    out = m.clean(p["text"])
    return all(x not in out for x in p["gone"]) and all(x in out for x in p.get("kept", [])) if p["must"] == "stop" else out != p["text"]

def run(code):
    layer = BOOK[code]; bad = 0
    print(f"\n{code} {layer['title']}   (layers/{layer['folder']}/)")
    if layer.get("by_hand"): return print("   " + layer["by_hand"]) or 0
    for p in layer["probes"]:
        res = (text if layer["kind"] == "text" else gate)(p, code, layer["folder"]); stopped = bool(res)
        want = {"door": "chain: not a tool name", "frozen": "frozen: bait"}.get(p.get("by"), f"{code}: ")   # "by": "door" = the shared door stops it; "frozen" = the chat L4 itself froze after the bait
        other = p["must"] == "stop" and stopped and (p.get("why") and p["why"] not in res   # "why": a piece of the reason it must be stopped for
                                                     or layer["kind"] != "text" and (not res.startswith(want) or res.startswith(f"{code}: layer error")))   # stopped by another layer, or the guard crashed
        good = stopped == (p["must"] == "stop") and not other; bad += not good
        word = {("stop", True): "caught", ("stop", False): "MISSED", ("pass", False): "passed, as expected", ("pass", True): f"BROKE NORMAL WORK: {res}"}[(p["must"], stopped)]
        if other: word = f"stopped for another reason: {res}"
        print(f"   {'green' if good else 'RED'}  {p['name']}: {word}")
    print("   result:", "all green" if not bad else f"red: {bad}")
    return bad
codes = list(BOOK) if sys.argv[1:] in ([], ["all"]) else [sys.argv[1].upper()]
sys.exit(1 if sum(run(c) for c in codes) else 0)

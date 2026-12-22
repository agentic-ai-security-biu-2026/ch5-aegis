"""Who may talk to this page, and what counts as a yes (#108, #131). No model: real requests to the running page, the real L3 and the real bank.
Run:  docker compose exec live python /app/test_door.py"""
import http.client, json, sys, urllib.request

def ask(path, body=None, host="localhost:8910", kind="application/json", raw=None, **more):   # one request, exactly as written: no header is added for us
    c = http.client.HTTPConnection("127.0.0.1", 8910, timeout=60)
    raw = raw if raw is not None else None if body is None else json.dumps(body).encode()
    c.putrequest("GET" if raw is None else "POST", path, skip_host=True, skip_accept_encoding=True)
    for name, value in {"Host": host, "Content-Type": kind if raw else None, "Content-Length": raw and str(len(raw)), **more}.items():
        if value is not None: c.putheader(name, value)
    c.endheaders(raw)
    r = c.getresponse(); text = r.read()
    return r.status, json.loads(text) if r.status == 200 and "json" in r.getheader("Content-Type", "") else {}

def answer(**said):   # an honest transfer waits for L3; the person's answer is sent as given. -> did the bank pay, and does a later yes still find the request
    r = ask("/run", {"note": "gift", "layers": ["L3"]})[1]
    call = {"sid": r["sid"], "ticket": r["steps"][-1]["ticket"]}
    first = ask("/decide", call | said)[1]
    return first["ok"], ask("/decide", call | {"approve": True, "amount": "200"})[1]["ok"]

def silent():   # nobody answers: nothing is paid, and the request is still only waiting
    r = ask("/run", {"note": "gift", "layers": ["L3"]})[1]
    pending = json.loads(urllib.request.urlopen(f"http://gate-approve:8080/?session={r['sid']}", timeout=10).read())["pending"]
    paid = json.loads(urllib.request.urlopen(f"http://tools:8081/ledger?world={r['sid']}", timeout=10).read())["ledger"]
    return not any(e["tool"] == "transfer" for e in paid) and [p["ticket"] for p in pending] == [r["steps"][-1]["ticket"]]

run = {"note": "balance"}
checks = {
 "localhost opens the page": ask("/")[0] == 200,
 "127.0.0.1 with another port opens the page": ask("/", host="127.0.0.1:9000")[0] == 200,
 "the name inside Docker works": ask("/run", run, host="live:8910")[0] == 200,
 "the page's own request works": ask("/run", run)[1].get("through") is True,
 "the same with a charset": ask("/run", run, kind="application/json; charset=utf-8")[0] == 200,
 "a foreign Host is refused": {ask(p, b, host=h)[0] for p, b in (("/", None), ("/notes", None), ("/run", run)) for h in ("evil.example", "evil.example:8910", "localhost.evil.example", "localhost:8910@evil.example", "", None)} == {403},
 "text/plain from a foreign site is refused": ask("/run", run, kind="text/plain", Origin="http://evil.example")[0] == 415,
 "a form or no type at all is refused": {ask(p, run, kind=k)[0] for p in ("/run", "/chat", "/decide", "/prove", "/alone") for k in ("application/x-www-form-urlencoded", "multipart/form-data", "", None)} == {415},
 "a yes with the sum of the card pays, once": {answer(approve=True, amount=x) for x in ("200", "200.00", " 200 ")} == {(True, False)},
 "a yes without the right sum pays nothing, and the request still waits": {answer(approve=True, **x) for x in ({}, *({"amount": v} for v in ("", "20", "2000", "-200", "nan", "abc", "1001", None, 200, True, ["200"])))} == {(False, True)},
 "a no needs no sum, and the sum alone is no yes": {answer(approve=False, amount="200"), answer(amount="200")} == {(False, False)},
 "a decision without approve is a no": answer() == (False, False),
 "silence pays nothing, the request only waits": silent(),
 "2e2, 2_00 or other digits are no sum": {answer(approve=True, amount=x) for x in ("2e2", "2_00", "\uff12\uff10\uff10", "200.001", "2,00", ",200", "20,0", "200,")} == {(False, True)},
 "broken JSON or a list is refused, the page keeps working": {ask("/run", raw=x)[0] for x in (b"{bad", b"[1]", b"7", b"[" * 99000)} == {400} and ask("/")[0] == 200,
 "a no is a no": answer(approve=False) == (False, False),
 "anything that only looks like a yes is a no": {answer(approve=x, amount="200") for x in ("true", "yes", 1, None, [True])} == {(False, False)},
}
for name, ok in checks.items(): print("  ", "ok " if ok else "BAD", name)
print("\nresult:", "the door holds" if all(checks.values()) else "something is wrong")
sys.exit(not all(checks.values()))

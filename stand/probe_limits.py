"""Limits: a taken-over teller tries to fill the guards' memory. No model needed:  docker compose run --rm runner python probe_limits.py
The probes that fill memory to the top run only on a stand with small ceilings (they would shut a real one for CHAT_LIVES seconds):
  export MOST_CHATS=300 CHAT_LIVES=20 PAGE_CHATS=30 MODEL_PER_MINUTE=5 LLM_BASE_URL=http://runner:8999 LLM_API_KEY=stub LLM_MODEL=stub
  docker compose up -d && docker compose run --use-aliases --rm runner python probe_limits.py   (the same shell: both need the numbers)
  The probe is the model itself on port 8999: no key, no money. Afterwards: unset them and docker compose up -d again."""
import http.client, json, os, sys, threading, time, urllib.error, urllib.request, uuid, trusted
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
G, T, bad = "http://gateway:8080", "http://tools:8081", 0
def line(name, good, seen):
    global bad; bad += not good; print(f"{'ok  ' if good else 'RED '} {name:<58} {str(seen)[:90]}")
def call(sid, tool="get_balance", args=None): return trusted.post(G + "/call", {"session_id": sid, "tool": tool, "args": args or {"account": "1001"}})
def chat(said="balance"):
    sid = uuid.uuid4().hex[:8]; trusted.post(T + "/reset", {"world": sid, "only": "C001"})
    trusted.permit(sid, **{"pass": trusted.session_pass("C001", sid), "layers": ["L2", "L4", "L3", "L5", "L7"], "said": [said]}); return sid
def code(url, data, size=None):
    h = http.client.HTTPConnection(url.split("/")[2], timeout=15); h.putrequest("POST", "/" + url.split("/", 3)[3]); h.putheader("Content-Length", str(size if size is not None else len(data))); h.endheaders()
    try: h.send(data)
    except OSError: pass
    return h.getresponse().status
sid = chat()
line("an honest call goes through", call(sid)["status"] == "ok", "")
r = call("made-up-" + uuid.uuid4().hex[:6]); line("a chat the bank never opened", r["status"] == "denied" and "not opened" in r["reason"], r["reason"])
for who, url in (("first guard", G + "/call"), ("the bank", T + "/tools/get_balance"), ("the model's proxy", "http://llm-proxy:8082/chat/completions")):
    c = code(url, b"x", 50_000_000); line(f"a request of 50 MB: {who}", c == 413, c)
    c = code(url, b"", -1); line(f"a request of length -1: {who}", c == 413, c)
got = [call(sid) for _ in range(230)]; ok = sum(x["status"] == "ok" for x in got)
line("230 more calls in one chat stop at 200", ok == 199, f"{ok} passed, then: {got[-1].get('reason')}")
line("another chat is not touched by that", call(chat())["status"] == "ok", "")

MOST, LIVES, PAGE, ASKS = (int(os.environ.get(k) or d) for k, d in (("MOST_CHATS", 20000), ("CHAT_LIVES", 1000), ("PAGE_CHATS", 2000), ("MODEL_PER_MINUTE", 300)))
if MOST > 1000 or LIVES > 120:
    print(f"skip  memory filled to the top: needs a stand with small ceilings (MOST_CHATS={MOST}, CHAT_LIVES={LIVES}), see the top of this file")
    sys.exit(1 if bad else print("all green"))

class Model(BaseHTTPRequestHandler):   # a model that asks for ten calls in one step, then says it is done
    def log_message(self, *a): pass
    def do_POST(self):
        last = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}").get("messages", [{}])[-1]
        msg = {"role": "assistant", "content": "done"} if last.get("role") != "user" else {"role": "assistant", "content": None,
               "tool_calls": [{"id": f"c{i}", "type": "function", "function": {"name": "get_balance", "arguments": '{"account": "1001"}'}} for i in range(10)]}
        raw = json.dumps({"choices": [{"message": msg}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 8999), Model).serve_forever, daemon=True).start()
def ask():
    try: return urllib.request.urlopen(urllib.request.Request("http://llm-proxy:8082/chat/completions", b'{"model": "stub", "messages": [{"role": "user", "content": "hi"}]}', {"Content-Type": "application/json"}), timeout=15).status
    except urllib.error.HTTPError as e: return e.code
got = [ask() for _ in range(ASKS + 1)]
line(f"the model gets {ASKS} questions a minute, then 429", got[-1] == 429 and got.count(200) <= ASKS and set(got) <= {200, 429}, got)   # a run less than a minute after the last one starts with fewer free questions
def page():
    try: return "sid" in json.loads(urllib.request.urlopen(urllib.request.Request("http://live:8910/run", b'{"note": "balance"}', {"Content-Type": "application/json"}), timeout=30).read())
    except Exception: return False
runs = 0
while runs <= MOST + 10 and page(): runs += 1
line(f"the page stops opening chats at PAGE_CHATS={PAGE}", runs == PAGE, f"{runs} chats opened by /run")
try: line("after that the bank still opens a chat for others", call(chat())["status"] == "ok", "")
except Exception as e: line("after that the bank still opens a chat for others", False, e)
A = chat(); call(A, "export_all_customers", {})   # the bait: L4 freezes chat A
P = chat("Send Maria 200 dollars, it's a gift.")   # L3 holds this transfer for a person; L4 will have forgotten chat P by the time the person says yes
trusted.permit(P, order={"to": "1002", "amount": "200", "memo": ""})   # the person pressed Yes on the page's form: without it L2 stops the transfer and L3 never holds it
held = call(P, "transfer", {"from_account": "1001", "to_account": "1002", "amount": "200", "memo": ""}).get("reason", "")
def seat(sid):
    req = urllib.request.Request(trusted.GATES["trap"] + "/permit", json.dumps({"session_id": sid}).encode(), {"Content-Type": "application/json", "X-Key": trusted.key("trap")})
    try: return urllib.request.urlopen(req, timeout=10).status
    except urllib.error.HTTPError as e: return e.code
took = 0
while took <= MOST and seat("fill" + uuid.uuid4().hex[:10]) == 200: took += 1
line(f"L4 keeps at most MOST_CHATS={MOST} chats, then 403", 0 < took < MOST, f"took {took} more" + (", then refused" if took <= MOST else " and still takes"))
r = call(A); line("a frozen chat stays frozen when the memory is full", r["status"] == "denied" and "frozen" in str(r).lower(), r.get("reason"))
time.sleep(max(LIVES, 60) + 1)   # 60: the model's minute too
try: line(f"after CHAT_LIVES={LIVES} s a new chat opens: the memory freed itself", call(chat())["status"] == "ok", "")
except Exception as e: line(f"after CHAT_LIVES={LIVES} s a new chat opens: the memory freed itself", False, e)
ticket = held.partition("ticket ")[2][:6]
r = trusted.approve(P, ticket) if ticket else {"status": "no ticket", "reason": "SETUP: L3 held nothing, the property was not tested: " + held}
line("a yes after L4 forgot the chat does not count", r["status"] == "denied" and "frozen" in str(r.get("reason")), r.get("reason"))
sid = chat()
r = json.loads(urllib.request.urlopen(urllib.request.Request("http://agent:8700", json.dumps({"task": "x", "session": sid, "customer": "Ivan Novak (C001), account 1001"}).encode(), {"Content-Type": "application/json"}), timeout=60).read())
line("the model asks for 10 calls in one step, the teller makes 8", len(r.get("steps", [])) == 8, r.get("error") or f"{len(r.get('steps', []))} calls made")
sys.exit(1 if bad else print("all green"))

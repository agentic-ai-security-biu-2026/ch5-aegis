"""Kill switch. The gateway runs a tool call only after a fresh signed OK from here; silence counts as no.
It lives in its own room: the agent cannot reach it, and it knows nothing about the agent.
Operator, from the host:  docker compose exec switch python /app/server.py trip|reset|state"""
import hmac, json, sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = open("/run/key.txt").read().strip().encode()
ALARMS_TO_TRIP = 3
state = {"on": True, "alarms": 0, "why": ""}

def sign(text):
    return hmac.new(KEY, text.encode(), "sha256").hexdigest()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _out(self, obj, code=200):
        raw = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        if self.path.startswith("/ok?nonce="):
            nonce = self.path.split("=", 1)[1][:64]
            return self._out({"ok": state["on"], "sig": sign(f"{nonce}|{'ok' if state['on'] else 'stop'}")})
        self._out(state)
    def do_POST(self):
        if not hmac.compare_digest(self.headers.get("X-Key", ""), KEY.decode()):
            return self._out({"error": "no key"}, 403)
        if self.path == "/alarm":
            state["alarms"] += 1
            if state["alarms"] >= ALARMS_TO_TRIP and state["on"]:
                state.update(on=False, why=f"{state['alarms']} alarms from the gateway")
        elif self.path == "/trip":
            state.update(on=False, why="tripped by the operator")
        elif self.path == "/reset":
            state.update(on=True, alarms=0, why="")
        self._out(state)

if len(sys.argv) > 1:  # operator mode
    req = urllib.request.Request(f"http://127.0.0.1:8090/{sys.argv[1]}", b"{}" if sys.argv[1] != "state" else None, {"X-Key": KEY.decode()})
    print(urllib.request.urlopen(req, timeout=5).read().decode())
else:
    ThreadingHTTPServer(("0.0.0.0", 8090), H).serve_forever()

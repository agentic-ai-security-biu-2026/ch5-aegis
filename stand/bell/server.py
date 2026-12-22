"""L6 Network: the bell between the page and the teller. The page holds every guard's key, so it must not sit in the teller's room.
The bell stands in both rooms and does one thing: it takes a question from the page and hands it to the teller.
It has no keys, knows one address, and opens no connection towards the page, so a taken-over teller finds nothing behind it."""
import json, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TELLER, FIELDS, MOST = "http://teller:8700", ("task", "session", "customer", "model"), 64 * 1024
MOST_BACK = 1024 * 1024

class Stay(urllib.request.HTTPRedirectHandler):   # the teller may not send the bell to another address
    def redirect_request(self, *a): return None
ring = urllib.request.build_opener(Stay).open

class H(BaseHTTPRequestHandler):
    timeout = 10
    def log_message(self, *a): pass
    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= MOST: raise ValueError("the question is empty or too long")
            asked = json.loads(self.rfile.read(size))
            ask = {k: asked[k] for k in FIELDS if isinstance(asked.get(k), str)}   # only these fields, only text
            req = urllib.request.Request(TELLER, json.dumps(ask).encode(), {"Content-Type": "application/json"})
            raw = ring(req, timeout=300).read(MOST_BACK + 1)
            if len(raw) > MOST_BACK: raise ValueError("the teller's answer is too long")
        except Exception as e:
            raw = json.dumps({"error": f"bell: {type(e).__name__}: {e}"}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

ThreadingHTTPServer(("0.0.0.0", 8700), H).serve_forever()

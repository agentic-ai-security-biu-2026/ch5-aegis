"""Audit journal in its own container. Every record carries the hash of the one before it, so a record that is
changed or removed later breaks the chain and /verify says where. Only the guards hold the key to write here."""
import hashlib, hmac, json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY, PATH, lock = open("/run/key.txt").read().strip(), "/data/audit.jsonl", threading.Lock()

def link(prev, event):
    return hashlib.sha256((prev + json.dumps(event, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()

def rows():
    try:
        return [json.loads(l) for l in open(PATH, encoding="utf-8") if l.strip()]
    except FileNotFoundError:
        return []

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _out(self, obj, code=200):
        raw = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):   # /verify: walk the chain from the first record
        prev = ""
        for n, r in enumerate(rows()):
            if r["prev"] != prev or r["hash"] != link(prev, r["event"]):
                return self._out({"ok": False, "broken_at": n, "records": len(rows())})
            prev = r["hash"]
        self._out({"ok": True, "records": len(rows())})
    def do_POST(self):
        event = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if not hmac.compare_digest(self.headers.get("X-Key", ""), KEY):
            return self._out({"error": "no key"}, 403)
        with lock:
            prev = (rows() or [{"hash": ""}])[-1]["hash"]
            open(PATH, "a", encoding="utf-8").write(json.dumps({"prev": prev, "event": event, "hash": link(prev, event)}, ensure_ascii=False) + "\n")
        self._out({"ok": True})

ThreadingHTTPServer(("0.0.0.0", 8070), H).serve_forever()

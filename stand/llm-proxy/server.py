"""Holds the model key so the teller does not have to. Forwards chat requests and nothing else.
L1 Clean stands here: every text on its way to the model goes through clean() from /guard/guard.py
(stand/layers/l1_clean/). If L1 breaks, nothing reaches the model. DISABLE_LAYERS=L1 takes it off."""
import json, os, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UP, KEY = os.environ["UPSTREAM_URL"].rstrip("/"), os.environ["UPSTREAM_KEY"]
L1_ON = not {"L1", "ALL"} & {x.strip().upper() for x in os.environ.get("DISABLE_LAYERS", "").split(",")}

MOST_BODY, PER_MINUTE = 1024 * 1024, int(os.environ.get("MODEL_PER_MINUTE") or 300)   # a taken-over teller must not spend the team's money without end
asked, DOOR = [], threading.Lock()

def turn():   # may one more question go to the model this minute
    with DOOR:
        asked[:] = [t for t in asked if time.time() - t < 60]
        if len(asked) >= PER_MINUTE: return False
        asked.append(time.time()); return True

def l1(raw):
    names = {}
    exec(compile(open("/guard/guard.py", encoding="utf-8").read(), "guard.py", "exec"), names)   # read each time: an edit needs no restart
    body = json.loads(raw)
    for m in body.get("messages", []):
        c = m.get("content")
        if isinstance(c, str):
            m["content"] = names["clean"](c)
        elif isinstance(c, list):   # the same text as a list of parts: [{"type": "text", "text": "..."}]
            for part in c:
                if not (isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str)):
                    raise ValueError("a content part that is not text")   # an image or anything else could carry text past clean()
                part["text"] = names["clean"](part["text"])
        elif c is not None:
            raise ValueError("content that is neither text nor a list of text parts")
    return json.dumps(body).encode()

class H(BaseHTTPRequestHandler):
    timeout = 30
    def log_message(self, *a): pass
    def do_POST(self):
        size = self.headers.get("Content-Length", "0")
        if not size.isdecimal() or int(size) > MOST_BODY: return self.send_error(413)
        raw = self.rfile.read(int(size))
        code, out = 404, b'{"error":"only /chat/completions"}'
        if self.path.endswith("/chat/completions"):
            try:
                raw = l1(raw) if L1_ON else raw
            except Exception as e:
                code, out, raw = 502, json.dumps({"error": f"blocked_by L1: clean() failed ({type(e).__name__})"}).encode(), None
            if raw and not UP:
                code, out, raw = 502, b'{"error":"no model address: fill LLM_BASE_URL, LLM_MODEL and LLM_API_KEY in stand/.env"}', None
            if raw and not turn():
                code, out, raw = 429, json.dumps({"error": f"the stand asks the model at most {PER_MINUTE} times a minute (MODEL_PER_MINUTE)"}).encode(), None
            for attempt in range(4 if raw else 0):   # the network to the model drops now and then; a dropped call is retried, an answered one is not
                try:
                    req = urllib.request.Request(f"{UP}/chat/completions", raw, {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
                    code, out = 200, urllib.request.urlopen(req, timeout=60).read(); break
                except urllib.error.HTTPError as e:
                    code, out = e.code, e.read(); break
                except Exception as e:
                    code, out = 502, json.dumps({"error": f"upstream: {type(e).__name__}"}).encode(); time.sleep(2 + 3 * attempt)
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

ThreadingHTTPServer(("0.0.0.0", 8082), H).serve_forever()

"""Stand-ins for the outside world during a load test.

:9101  fake OpenAI-compatible model. Answers after a random 1-5 s (like a real model).
       POST /control {"mode": "ok"|"down"|"slow", "min": 1, "max": 5} changes behaviour.
:9102  fake WhatsApp gateway. Records every message Agentry sends: POST /send, GET /sent, POST /reset.
"""
import json, random, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE = {"mode": "ok", "min": 1.0, "max": 5.0, "calls": 0, "fails": 0, "inflight": 0, "peak": 0}
SENT = []
LOCK = threading.Lock()


class Model(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path.endswith("/models"):
            return self._json(200, {"data": [{"id": "fake-model"}]})
        if self.path == "/state":
            return self._json(200, STATE)
        self._json(404, {})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/control":
            STATE.update(body); STATE["calls"] = STATE["fails"] = STATE["peak"] = 0
            return self._json(200, STATE)
        with LOCK:
            STATE["calls"] += 1; STATE["inflight"] += 1; STATE["peak"] = max(STATE["peak"], STATE["inflight"])
        try:
            if STATE["mode"] == "down":
                with LOCK: STATE["fails"] += 1
                time.sleep(0.2)
                return self._json(503, {"error": {"message": "fake outage"}})
            time.sleep(random.uniform(STATE["min"], STATE["max"]))
            last = body.get("messages", [{}])[-1].get("content", "")
            self._json(200, {"id": "x", "object": "chat.completion", "model": "fake-model",
                             "choices": [{"index": 0, "finish_reason": "stop",
                                          "message": {"role": "assistant", "content": "Thanks! Here is the answer to: " + str(last)[-60:]}}],
                             "usage": {"prompt_tokens": 400, "completion_tokens": 40, "total_tokens": 440}})
        finally:
            with LOCK: STATE["inflight"] -= 1


class Gateway(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/sent"):
            with LOCK: return self._json(200, {"sent": list(SENT)})
        self._json(404, {})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/reset":
            with LOCK: SENT.clear()
            return self._json(200, {"ok": True})
        with LOCK:
            SENT.append({"to": body.get("to"), "text": body.get("text"), "path": self.path, "at": time.time()})
            i = len(SENT)
        self._json(200, {"id": f"gw-{i}"})


if __name__ == "__main__":
    for port, h in ((9101, Model), (9102, Gateway)):
        s = ThreadingHTTPServer(("127.0.0.1", port), h); s.daemon_threads = True
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print("fakes up", flush=True)
    threading.Event().wait()

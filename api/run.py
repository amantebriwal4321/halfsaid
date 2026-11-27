import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from halfsaid.runner import run_request  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, {})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
            text = str(data.get("text", ""))[:600]
            if not text.strip():
                return self._send(400, {"error": "empty request"})
            res = run_request(text, max_searches=max(1, min(10, int(data.get("max_searches", 3)))),
                              threshold=max(0.1, min(1.0, float(data.get("threshold", 0.7)))),
                              confirm=data.get("confirm", "clause") if data.get("confirm") in ("none", "clause", "always") else "clause")
            self._send(200, res)
        except Exception as e:  # keep the demo alive, report the error
            self._send(500, {"error": str(e)})

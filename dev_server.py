"""Local server for the demo: python dev_server.py  ->  http://localhost:8000"""
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from halfsaid.runner import run_request

PUBLIC = Path(__file__).resolve().parent / "public"


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(PUBLIC), **k)

    def do_POST(self):
        if self.path != "/api/run":
            return self.send_error(404)
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        res = run_request(data.get("text", ""), data.get("max_searches", 3), data.get("threshold", 0.7), data.get("confirm", "clause"))
        body = json.dumps(res).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("http://localhost:8000")
    ThreadingHTTPServer(("0.0.0.0", 8000), H).serve_forever()

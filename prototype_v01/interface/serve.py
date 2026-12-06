from __future__ import annotations

from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import os

PORT = 8011
API_TARGET = "http://127.0.0.1:8000"
ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        super().end_headers()

    def _proxy(self):
        target = API_TARGET + self.path
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length > 0 else None
        headers = {}
        ct = self.headers.get("Content-Type")
        if ct:
            headers["Content-Type"] = ct
        req = Request(target, data=body, headers=headers, method=self.command)
        try:
            with urlopen(req, timeout=60) as resp:
                data = resp.read()
                self.send_response(resp.status)
                resp_ct = resp.headers.get("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Type", resp_ct)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except HTTPError as e:
            data = e.read()
            self.send_response(e.code)
            self.send_header("Content-Type", e.headers.get("Content-Type", "application/json; charset=utf-8"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except URLError as e:
            msg = ('{"detail":"تعذر الاتصال بخادم P09 على المنفذ 8000. شغّل prototype_v01 أولاً."}').encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)

    def do_GET(self):
        if self.path.startswith("/api/") or self.path == "/api":
            return self._proxy()
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/") or self.path == "/api":
            return self._proxy()
        self.send_error(405, "Method Not Allowed")

    def log_message(self, fmt, *args):
        # quieter
        super().log_message(fmt, *args)


if __name__ == "__main__":
    print(f"Serving NTeam_Interface on http://127.0.0.1:{PORT} (proxy /api -> {API_TARGET})")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

"""Social Bridge Web Dashboard."""

import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent

ui_html_path = HERE.parent / "static" / "index.html"
if ui_html_path.exists():
    UI_HTML = ui_html_path.read_text(encoding="utf-8")
else:
    UI_HTML = "<html><body><h1>Social Bridge UI</h1><p>UI not found.</p></body></html>"

_jobs = []
_jobs_lock = threading.Lock()
_logs = []


def add_log(msg):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    _logs.append(line)
    print(line, flush=True)


def run_job(label, fn, args):
    job_id = f"job-{len(_jobs)+1}"
    job = {"id": job_id, "label": label, "status": "running", "detail": "", "created": datetime.now().isoformat()}
    with _jobs_lock:
        _jobs.insert(0, job)

    def work():
        try:
            out = fn(args)
            with _jobs_lock:
                job["status"] = "done"
                job["detail"] = json.dumps(out)[:500]
        except Exception as e:
            with _jobs_lock:
                job["status"] = "fail"
                job["detail"] = str(e)

    threading.Thread(target=work, daemon=True).start()
    return job_id


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html, status=200):
        body = html.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self._send_html(UI_HTML)
        elif self.path == "/api/status":
            self._send_json({"ok": True, "jobs": _jobs[:10], "logs": _logs[-50:]})
        elif self.path == "/api/health":
            self._send_json({"ok": True, "service": "social-bridge-ui"})
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(body) if body else {}
        except Exception:
            data = {}
        self._send_json({"ok": True, "received": data})


def main(host="127.0.0.1", port=8787):
    server = ThreadingHTTPServer((host, port), Handler)
    add_log(f"Social Bridge UI running on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
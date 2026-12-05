"""``http.server``-based JSON API.

Endpoints:

``GET  /health``         liveness plus the config fingerprint
``GET  /problems``       the problem list, one row each
``POST /run``            solve one problem; body ``{"pid": "imp-3"}``
``POST /bench``          solve a bundle; body ``{"bundle": "core"}``

Every response is JSON, including errors, so a client never has to parse HTML
to find out what went wrong.  ``POST`` bodies are capped at 64 KiB - not for
security (this binds to localhost by default) but because an unbounded read is
how a stray ``curl`` of a large file turns into an out-of-memory report.
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..agents.mock import SkillBackend
from ..eval.metrics import aggregate
from ..loop.runner import Runner
from ..problems import registry

MAX_BODY = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    server_version = "proofmesh/1.0"
    cfg = None

    # -- plumbing -------------------------------------------------------
    def log_message(self, fmt, *args):
        # Quiet by default: the CLI is the primary interface and a per-request
        # log line on stderr makes ``serve`` unusable in a pipeline.
        pass

    def _send(self, code, payload):
        body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            return None, "body too large"
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except ValueError as exc:
            return None, "bad json: %s" % exc
        if not isinstance(data, dict):
            return None, "body must be a json object"
        return data, None

    # -- verbs ----------------------------------------------------------
    def do_GET(self):                                  # noqa: N802
        if self.path in ("/health", "/healthz"):
            return self._send(200, {"ok": True,
                                    "config": self.cfg.fingerprint(),
                                    "problems": len(registry.load("all"))})
        if self.path == "/problems":
            rows = [{"pid": p.pid, "bundle": p.bundle,
                     "target": p.target.label,
                     "difficulty": round(p.difficulty, 3)}
                    for p in registry.load("all")]
            return self._send(200, {"problems": rows})
        return self._send(404, {"error": "no such path", "path": self.path})

    def do_POST(self):                                 # noqa: N802
        data, err = self._body()
        if err:
            return self._send(400, {"error": err})
        if self.path == "/run":
            pid = data.get("pid")
            try:
                problem = registry.problem(pid)
            except Exception as exc:                   # noqa: BLE001
                return self._send(404, {"error": str(exc)})
            res = Runner(self.cfg, SkillBackend()).run(problem)
            return self._send(200, res.to_dict())
        if self.path == "/bench":
            bundle = data.get("bundle") or "core"
            problems = registry.load(bundle)
            runner = Runner(self.cfg, SkillBackend())
            results = [runner.run(p) for p in problems]
            return self._send(200, aggregate(results))
        return self._send(404, {"error": "no such path", "path": self.path})


def make_server(cfg, host="127.0.0.1", port=8000):
    handler = type("BoundHandler", (Handler,), {"cfg": cfg})
    return ThreadingHTTPServer((host, port), handler)


def serve_forever(cfg, host="127.0.0.1", port=8000):
    import sys
    httpd = make_server(cfg, host, port)
    sys.stdout.write("proofmesh serve on http://%s:%d" % (host, port))
    sys.stdout.write(chr(10))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        sys.stdout.write("stopped" + chr(10))
    finally:
        httpd.server_close()
    return 0

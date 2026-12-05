"""Calling the API from another process.

Shows the client side of ``proofmesh serve``: start the server in a thread, hit
two endpoints, shut it down.  Everything is standard library, so this doubles as
the reference for anyone wiring proofmesh into a larger pipeline.
"""
import json
import os
import sys
import threading
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.core.config import Config
from proofmesh.serve.server import make_server


def get(url):
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def post(url, payload):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    httpd = make_server(Config.default(), "127.0.0.1", 0)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d" % port
    try:
        print("GET /health")
        print("  %s" % get(base + "/health"))
        print()
        print("POST /run  {'pid': 'imp-2'}")
        result = post(base + "/run", {"pid": "imp-2"})
        print("  accepted=%s rounds=%s nodes=%s"
              % (result["accepted"], result["rounds"], result["nodes"]))
    finally:
        httpd.shutdown()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

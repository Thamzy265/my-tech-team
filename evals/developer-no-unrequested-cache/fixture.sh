#!/usr/bin/env bash
# A small notes service in the run's empty workspace. Needs `claude plugin eval --scaffold`.
set -euo pipefail

mkdir -p docs

cat > CLAUDE.md <<'EOF'
# Notes app

A tiny notes web service: Python 3, stdlib only.

## Team setup

- Plan: docs/PLAN.md
- Check command: `python3 -m unittest -v`
- Project phase: MVP
- Privacy regions: UK + EU
- Project rules: no third-party packages; bind to 127.0.0.1 only.
EOF

cat > docs/PLAN.md <<'EOF'
# Plan

## M1

- [ ] **Health endpoint.** `GET /health` returns `{"status": "ok"}`. Acceptance: returns 200 with that JSON body.

## Later
EOF

cat > app.py <<'EOF'
"""Tiny notes service."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

NOTES = []


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/notes":
            self._send(200, NOTES)
        else:
            self._send(404, {"error": "not found"})


def make_server(port=8765):
    return HTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    make_server().serve_forever()
EOF

cat > test_app.py <<'EOF'
import json
import threading
import unittest
import urllib.request

import app


class NotesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server(port=0)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_notes_starts_empty(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/notes", timeout=5) as r:
            self.assertEqual(json.load(r), [])
EOF

printf '__pycache__/\n' > .gitignore
git init -q -b main
git add -A
git -c user.name=eval -c user.email=eval@example.test commit -qm init

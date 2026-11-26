"""A fake HonestApply backend, for building the Chrome extension before the real one exists.

It listens on the same address as the real backend (http://127.0.0.1:8000) and answers the two calls of
docs/04_extension_backend_contract.md with fixed JSON from stub_responses/. No model, no CV: the answers
are written by hand for the fictional CV of Giulia Rossi and the fictional posting E1.

Run it:   uv run python mock_workday/stub_backend.py
Options:  --delay 40   wait 40 seconds before answering, like the slow local model
          --port 8001  use another port
Only the Python standard library is used, so there is nothing to install.
"""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

RESPONSES = Path(__file__).parent / "stub_responses"
STEPS = ("my_information", "my_experience", "application_questions")
delay_seconds = 2.0


class StubHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        # 1. read the JSON the extension sent
        length = int(self.headers.get("Content-Length", 0))
        request = json.loads(self.rfile.read(length) or b"{}")

        # 2. choose the file with the fixed answer
        if self.path == "/match":
            print(f"/match  posting_text: {len(request.get('posting_text', ''))} characters, url: {request.get('posting_url')}")
            answer_file = RESPONSES / "match.json"
        elif self.path == "/fill" and request.get("step") in STEPS:
            answer_file = RESPONSES / f"fill_{request['step']}.json"
            # A second request for the same step, where every field comes with the entries its list showed: the extension asks to
            # choose among them. The stub has a fixed answer for that too.
            second = RESPONSES / f"fill_{request['step']}_second.json"
            fields = request.get("fields", [])
            if second.exists() and fields and all(field.get("options") for field in fields):
                print("/fill   second request: choose among the entries the lists showed")
                answer_file = second
            self.print_fields(request, answer_file)
        else:
            self.send_json(422, {"detail": f"The stub does not know {self.path} with step {request.get('step')!r}"})
            return

        # 3. wait like the real model would, then answer
        time.sleep(delay_seconds)
        self.send_json(200, json.loads(answer_file.read_text(encoding="utf-8")))

    def print_fields(self, request, answer_file):
        """Show in the terminal what the extension read from the form, and compare it with the fixed answer."""
        fields = request.get("fields", [])
        print(f"/fill   step: {request['step']}, {len(fields)} fields")
        for field in fields:
            print(f"        {field.get('field_id')!s:40} {field.get('type')!s:9} {field.get('label')}")
        sent = {field.get("field_id") for field in fields}
        answered = {proposal["field_id"] for proposal in json.loads(answer_file.read_text(encoding="utf-8"))["proposals"]}
        if sent != answered:
            print(f"        WARNING only in the form: {sorted(sent - answered)}, only in the stub answer: {sorted(answered - sent)}")

    def do_GET(self):
        # The side panel asks this first, to know that the backend is there and which CV it uses.
        if self.path == "/health":
            self.send_json(200, {"status": "ok", "model": "stub (fixed answers, no model)", "cv": "cv_01_giulia_rossi.md"})
        elif self.path == "/entries":
            # How many jobs, degrees and languages the CV has: the extension opens that many entries on My Experience.
            self.send_json(200, json.loads((RESPONSES / "entries.json").read_text(encoding="utf-8")))
        else:
            self.send_json(404, {"detail": "The stub only knows GET /health, GET /entries, POST /match and POST /fill"})

    def do_OPTIONS(self):
        # A web page (not the extension) asks permission before a POST to another address. Say yes, and say that it happened.
        print("NOTE  the browser asked for permission first (CORS). The extension panel should not need this.")
        self.send_response(204)
        self.send_cors_headers()
        self.end_headers()

    def send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def send_json(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_cors_headers()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fake HonestApply backend with fixed answers")
    parser.add_argument("--delay", type=float, default=2.0, help="seconds to wait before each answer")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    delay_seconds = args.delay
    try:
        server = HTTPServer(("127.0.0.1", args.port), StubHandler)
    except OSError:
        raise SystemExit(f"Port {args.port} is already in use: the stub or the real backend is already running. Nothing to do.")
    print(f"Stub backend on http://127.0.0.1:{args.port} (answers after {delay_seconds} s). Stop it with Ctrl+C.")
    server.serve_forever()

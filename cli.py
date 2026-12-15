"""ReelName 1.3.2. UTF-8 command line, newline-delimited JSON and a local HTTP service."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "lib")]
from worker import load, parse

VERSION = "1.3.2"
MAX_BODY = 1024 * 1024
DEFAULTS = dict(airDate=None, part=None, absolute=[], special=[], seasons=[], seasonEpisodes=[])
BAD = {"error": "Expected a filename and optional parent, or 1 to 128 items."}


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf8")


def predict(engine, request):
    if not isinstance(request, dict):
        raise ValueError()
    multiple = "items" in request
    if multiple and set(request) != {"items"}:
        raise ValueError()
    items = request["items"] if multiple else [request]
    if not isinstance(items, list) or not 1 <= len(items) <= 128:
        raise ValueError()
    for row in items:
        if (not isinstance(row, dict) or set(row) - {"filename", "parent"} or
                not isinstance(row.get("filename"), str) or not row["filename"] or len(row["filename"]) > 4096 or
                (row.get("parent") is not None and (not isinstance(row["parent"], str) or len(row["parent"]) > 8192))):
            raise ValueError()
    results = [DEFAULTS | row for row in parse(engine, {"items": items})["results"]]
    return {"results": results} if multiple else results[0]


def serve(engine, host, port):
    from http.server import BaseHTTPRequestHandler
    from transport import Busy, Dispatcher, Server
    engine = Dispatcher(engine)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *args):
            pass

        def send_json(self, code, value):
            data = encode(value)
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health":
                return self.send_json(200, dict(version=VERSION, model="R283", ready=True))
            self.send_json(404, {"error": "Unknown endpoint"})

        def do_POST(self):
            if self.path != "/parse":
                return self.send_json(404, {"error": "Unknown endpoint"})
            if self.headers.get_content_type() != "application/json":
                return self.send_json(415, {"error": "Use application/json"})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= MAX_BODY:
                    return self.send_json(413, {"error": "Expected 1 to 1048576 bytes"})
                output = predict(engine, json.loads(self.rfile.read(n).decode("utf-8-sig")))
                encode(output)
            except (ValueError, UnicodeError, RecursionError):
                return self.send_json(400, BAD)
            except Busy:
                return self.send_json(503, {"error": "Server busy"})
            except Exception:
                return self.send_json(500, {"error": "Inference failed"})
            self.send_json(200, output)

    with Server((host, port), Handler) as httpd:
        print(f"ReelName {VERSION} listening on {host}:{port}", file=sys.stderr, flush=True)
        httpd.serve_forever()


def main():
    ap = argparse.ArgumentParser(prog="ReelName")
    ap.add_argument("--version", action="version", version="ReelName 1.3.2 (R283)")
    modes = ap.add_mutually_exclusive_group(required=True)
    modes.add_argument("filename", nargs="?")
    modes.add_argument("--jsonl", action="store_true", help="One UTF-8 JSON object per line")
    modes.add_argument("--serve", action="store_true", help="Local HTTP API, no authentication")
    ap.add_argument("--parent")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8776)
    args = ap.parse_args()
    if args.filename is None and args.parent is not None:
        ap.error("--parent requires a filename")
    engine = load()
    if args.serve:
        return serve(engine, args.host, args.port)
    if args.jsonl:
        for line in sys.stdin.buffer:
            try:
                if len(line) > MAX_BODY:
                    raise ValueError()
                value = encode(predict(engine, json.loads(line.decode("utf-8-sig"))))
            except (ValueError, UnicodeError, RecursionError):
                value = encode(BAD)
            except Exception:
                value = encode({"error": "Inference failed"})
            sys.stdout.buffer.write(value + b"\n")
            sys.stdout.buffer.flush()
        return
    try:
        answer = predict(engine, dict(filename=args.filename, parent=args.parent))
    except ValueError:
        ap.error(BAD["error"])
    sys.stdout.buffer.write(encode(answer) + b"\n")


if __name__ == "__main__":
    main()

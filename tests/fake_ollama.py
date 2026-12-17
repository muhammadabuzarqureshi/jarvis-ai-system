"""A small stand-in for Ollama, so the tests need no models."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeOllama:
    def __init__(self, port=0):
        self.models = ["alpha:1b", "beta:2b"]
        self.requests = []
        self.delay = 0  # seconds between two pieces
        self.reply = lambda body: "Hello, Sir."
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def _json(self, status, data):
                body = json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/api/tags":
                    self._json(200, {"models": [{"name": m} for m in outer.models]})
                else:
                    self._json(404, {"error": "not found"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append((self.path, body))
                if body["model"] not in outer.models:
                    return self._json(404, {"error": f"model '{body['model']}' not found"})
                text = outer.reply(body)
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                # Very small pieces, so tags and fences arrive broken up.
                for start in range(0, len(text), 3):
                    line = {"message": {"content": text[start:start + 3]}, "done": False}
                    self.wfile.write((json.dumps(line) + "\n").encode())
                    self.wfile.flush()
                    time.sleep(outer.delay)
                self.wfile.write(b'{"message":{"content":""},"done":true}\n')
                return None

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


if __name__ == "__main__":
    import sys
    fake = FakeOllama(int(sys.argv[1]) if len(sys.argv) > 1 else 11434)
    print("Fake Ollama on", fake.url, flush=True)
    threading.Event().wait()

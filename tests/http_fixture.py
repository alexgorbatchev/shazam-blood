"""Loopback-only fixture. Its parent owns the process and its listening socket."""

import gzip
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


class Fixture(BaseHTTPRequestHandler):
    marker = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    first_post = None
    location_hits = 0

    def log_message(self, *_):
        pass

    def reply(self, status, body=None, *, compressed=False):
        data = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        if compressed:
            data = gzip.compress(data)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/delayed":
            self.marker.touch()
            time.sleep(8)
            return self.reply(200, {"matches": []})
        if self.path == "/retry":
            if self.marker.exists():
                return self.reply(400, {"message": "unexpected retry"})
            self.reply(503, {"retry": True})
            self.marker.touch()
            return
        signature = data["signature"]
        expected_headers = (
            self.headers["Accept-Language"] == "en-US"
            and self.headers["X-Fixture"] == "test"
            and self.headers["Content-Type"] == "application/json"
        )
        if (
            self.path != "/recognize"
            or not expected_headers
            or data["timezone"] != "Europe/Moscow"
            or not isinstance(data["timestamp"], int)
            or data["context"] != {}
            or data["geolocation"] != {}
            or signature["samplems"] != 1000
            or not signature["uri"].startswith("data:audio/vnd.shazam.sig;base64,")
        ):
            return self.reply(400, {"received": data, "path": self.path})
        if Fixture.first_post is None:
            Fixture.first_post = data
            return self.reply(503, {"retry": True})
        if Fixture.first_post["signature"] != signature:
            return self.reply(400, {"mismatched_signature": signature})
        self.reply(
            200,
            {
                "track": {"key": "42", "title": "Fixture", "subtitle": "Synth"},
                "unknown": {"value": 9007199254740993},
            },
            compressed=True,
        )

    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query, keep_blank_values=True)
        if url.path in ("/locations", "/other-locations"):
            Fixture.location_hits += 1
            return self.reply(200, {
                "hits": Fixture.location_hits,
                "global": {
                    "top": {"listid": "world"},
                    "genres": [{"name": "Electronic", "urlName": "electronica", "listid": "global-genre"}],
                },
                "countries": [{
                    "id": "GB",
                    "listid": "country",
                    "cities": [{"name": "London", "listid": "city"}],
                    "genres": [{"name": "Electronic", "listid": "country-genre"}],
                }],
            })
        if url.path == "/empty":
            return self.reply(204)
        if url.path == "/bad-json":
            self.send_response(200)
            self.send_header("Content-Length", "1")
            self.end_headers()
            self.wfile.write(b"{")
            return
        if url.path == "/missing":
            return self.reply(404, {"message": "missing"})
        if url.path == "/services/amapi/v1/catalog/GB/albums/42":
            return self.reply(200, {"data": [{"id": "42", "unmodeled": True}]})
        self.reply(200, {"path": url.path, "query": query})


with HTTPServer(("127.0.0.1", 0), Fixture) as server:
    print(server.server_port, flush=True)
    server.serve_forever()

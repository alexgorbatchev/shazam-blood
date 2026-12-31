"""Loopback-only fixture. Its parent owns the process and its listening socket."""

import gzip
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from select import select
from socketserver import TCPServer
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

    def related(self, track, query):
        if track == "900":
            self.marker.touch()
            readable, _, _ = select([self.connection], [], [], 2)
            if not readable:
                return self.reply(200, {"tracks": []})
            if self.connection.recv(1) == b"":
                print("closed", flush=True)
            return
        if track == "901":
            if self.marker.exists():
                print("retried", flush=True)
                return self.reply(400, {"message": "unexpected retry"})
            self.reply(503, {"retry": True})
            self.marker.touch()
            return
        if track == "404":
            return self.reply(404, {"message": "missing related tracks"})
        if track == "302":
            self.send_response(302)
            self.send_header("Location", "/empty")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if track == "413":
            self.send_response(200)
            self.send_header("Content-Length", str(16 * 1024 * 1024 + 1))
            self.end_headers()
            return
        return self.reply(200, {
            "query": query,
            "accept": self.headers["Accept"],
            "language": self.headers["Accept-Language"],
            "user_agent": self.headers["User-Agent"],
            "fixture": self.headers["X-Fixture"],
            "unknown": 9007199254740993,
        }, compressed=True)

    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query, keep_blank_values=True)
        related_prefix = "/shazam/v3/en-US/GB/web/-/tracks/track-similarities-id-"
        if self.marker is not None and url.path.startswith(related_prefix):
            return self.related(url.path.removeprefix(related_prefix), query)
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


class Loopback(HTTPServer):
    def server_bind(self):
        # HTTPServer would reverse-resolve the address, which can outlast the tests'
        # startup deadline on a host with a slow resolver.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = "localhost", self.server_address[1]


with Loopback(("127.0.0.1", 0), Fixture) as server:
    print(server.server_port, flush=True)
    server.serve_forever()

"""Serve one fictional response on loopback for header assessment."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class DemoResponse(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(b"<!doctype html><title>Bayyinah header fixture</title><p>Fictional response</p>")


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8095), DemoResponse) as site:
        site.serve_forever()

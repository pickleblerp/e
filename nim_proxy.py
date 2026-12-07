#!/usr/bin/env python3
"""
nim-cors-proxy — NVIDIA NIM CORS fix (Render/Railway ready)
Based on Breaking Circuits LLC nim-cors-proxy (MIT)
"""

import argparse, json, os, sys, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_PORT = int(os.environ.get("PORT", 8765))
DEFAULT_HOST = "0.0.0.0"
NIM_BASE = "https://integrate.api.nvidia.com/v1"

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, Accept, X-Requested-With",
    "Access-Control-Max-Age": "86400",
}
FORWARD_HEADERS = {"Content-Type", "Authorization", "Accept"}


class NIMProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print(f"  {self.command} {self.path} → {fmt % args}", flush=True)

    def send_cors_headers(self):
        for k, v in CORS_HEADERS.items():
            self.send_header(k, v)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path in ("/", "/health"):
            body = json.dumps({
                "status": "running",
                "proxy": f"0.0.0.0:{self.server.server_address[1]} → {NIM_BASE}",
            }, indent=2).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(body)
            return
        self._proxy_request("GET", None)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length > 0 else None
        self._proxy_request("POST", body)

    def _proxy_request(self, method, body):
        target = NIM_BASE + self.path
        headers = {k: v for k, v in self.headers.items() if k in FORWARD_HEADERS}
        headers.setdefault("Content-Type", "application/json")
        headers.setdefault("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36")
        req = urllib.request.Request(target, data=body, headers=headers, method=method)

        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                self.send_response(resp.status)
                self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                self.send_header("Cache-Control", "no-cache")
                self.send_cors_headers()
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                while True:
                    chunk = resp.read(1024)
                    if not chunk:
                        break
                    self.wfile.write(b"%x\r\n" % len(chunk) + chunk + b"\r\n")
                    self.wfile.flush()
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()

        except urllib.error.HTTPError as e:
            err = e.read()
            try:
                self.send_response(e.code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(err)))
                self.send_cors_headers()
                self.end_headers()
                self.wfile.write(err)
            except (BrokenPipeError, ConnectionResetError):
                pass

        except Exception as e:
            msg = json.dumps({"error": str(e)}).encode()
            try:
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(msg)))
                self.send_cors_headers()
                self.end_headers()
                self.wfile.write(msg)
            except (BrokenPipeError, ConnectionResetError):
                pass


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--host", type=str, default=DEFAULT_HOST)
    a = p.parse_args()
    print(f"[NIM Proxy] listening on {a.host}:{a.port} → {NIM_BASE}", flush=True)
    server = ThreadingHTTPServer((a.host, a.port), NIMProxyHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()

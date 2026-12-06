#!/usr/bin/env python3
"""
nim-cors-proxy — NVIDIA NIM CORS fix for browser-based apps
By Breaking Circuits LLC | MIT License
https://github.com/breakingcircuitsllc/nim-cors-proxy

NVIDIA's integrate.api.nvidia.com does not set CORS headers,
blocking direct browser fetch() calls. This proxy adds them.

Usage:
    python3 nim_proxy.py
    python3 nim_proxy.py --port 8765
    python3 nim_proxy.py --port 8765 --host 0.0.0.0

Then point your app at http://localhost:8765 instead of
https://integrate.api.nvidia.com/v1
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

DEFAULT_PORT = 8765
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
    def log_message(self, fmt, *args):
        print(f"  {self.command} {self.path} → {fmt % args}")

    def send_cors_headers(self):
        for key, val in CORS_HEADERS.items():
            self.send_header(key, val)

    def do_OPTIONS(self):
        """Handle CORS preflight"""
        self.send_response(204)
        self.send_cors_headers()
        self.end_headers()

    def do_GET(self):
        """Health check + proxy GET requests"""
        if self.path == "/" or self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "running",
                "proxy": f"localhost:{self.server.server_address[1]} → {NIM_BASE}",
                "by": "Breaking Circuits LLC",
                "repo": "github.com/breakingcircuitsllc/nim-cors-proxy"
            }, indent=2).encode())
            return

        self._proxy_request("GET", None)

    def do_POST(self):
        """Proxy POST to NIM"""
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length > 0 else None
        self._proxy_request("POST", body)

    def _proxy_request(self, method, body):
        target = NIM_BASE + self.path
        headers = {
            k: v for k, v in self.headers.items()
            if k in FORWARD_HEADERS
        }
        headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(
            target,
            data=body,
            headers=headers,
            method=method
        )

        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                resp_body = resp.read()
                self.send_response(resp.status)
                self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                self.send_cors_headers()
                self.end_headers()
                self.wfile.write(resp_body)

        except urllib.error.HTTPError as e:
            err_body = e.read()
            self.send_response(e.code)
            self.send_header("Content-Type", "application/json")
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(err_body)

        except urllib.error.URLError as e:
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(json.dumps({
                "error": f"Upstream connection failed: {e.reason}"
            }).encode())

        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())


def main():
    parser = argparse.ArgumentParser(description="NVIDIA NIM CORS Proxy")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--host", type=str, default=DEFAULT_HOST)
    args = parser.parse_args()

    print(f"""
╔══════════════════════════════════════════════════════╗
║           NIM CORS Proxy — Breaking Circuits         ║
╠══════════════════════════════════════════════════════╣
║  Proxy:    http://{args.host}:{args.port}
║  Target:   {NIM_BASE}
║  Health:   http://{args.host}:{args.port}/health
╠══════════════════════════════════════════════════════╣
║  Point your app at http://{args.host}:{args.port}
║  instead of https://integrate.api.nvidia.com/v1
║  Ctrl+C to stop
╚══════════════════════════════════════════════════════╝
""")

    server = HTTPServer((args.host, args.port), NIMProxyHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[NIM Proxy] Stopped.")
        sys.exit(0)


if __name__ == "__main__":
    main()

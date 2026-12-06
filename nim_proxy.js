#!/usr/bin/env node
/**
 * nim-cors-proxy — NVIDIA NIM CORS fix for browser-based apps
 * By Breaking Circuits LLC | MIT License
 * https://github.com/breakingcircuitsllc/nim-cors-proxy
 *
 * Usage:
 *   node nim_proxy.js
 *   node nim_proxy.js --port 8765
 *   PORT=8765 node nim_proxy.js
 */

const http = require("http");
const https = require("https");
const { URL } = require("url");

const PORT = parseInt(process.env.PORT) || parseInt(process.argv.find(a => a.startsWith("--port="))?.split("=")[1]) || 8765;
const HOST = process.env.HOST || "localhost";
const NIM_BASE = "https://integrate.api.nvidia.com/v1";

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, Accept, X-Requested-With",
  "Access-Control-Max-Age": "86400",
};

const FORWARD_HEADERS = new Set(["content-type", "authorization", "accept"]);

const server = http.createServer((req, res) => {
  // CORS preflight
  if (req.method === "OPTIONS") {
    res.writeHead(204, CORS_HEADERS);
    res.end();
    return;
  }

  // Health check
  if (req.url === "/" || req.url === "/health") {
    res.writeHead(200, { "Content-Type": "application/json", ...CORS_HEADERS });
    res.end(JSON.stringify({
      status: "running",
      proxy: `${HOST}:${PORT} → ${NIM_BASE}`,
      by: "Breaking Circuits LLC",
      repo: "github.com/breakingcircuitsllc/nim-cors-proxy"
    }, null, 2));
    return;
  }

  const target = new URL(NIM_BASE + req.url);
  const forwardHeaders = Object.fromEntries(
    Object.entries(req.headers).filter(([k]) => FORWARD_HEADERS.has(k.toLowerCase()))
  );

  const options = {
    hostname: target.hostname,
    path: target.pathname + target.search,
    method: req.method,
    headers: forwardHeaders,
  };

  console.log(`  ${req.method} ${req.url} → ${target.href}`);

  const proxy = https.request(options, (nimRes) => {
    res.writeHead(nimRes.statusCode, {
      "Content-Type": nimRes.headers["content-type"] || "application/json",
      ...CORS_HEADERS,
    });
    nimRes.pipe(res);
  });

  proxy.on("error", (err) => {
    console.error(`  Proxy error: ${err.message}`);
    res.writeHead(502, { "Content-Type": "application/json", ...CORS_HEADERS });
    res.end(JSON.stringify({ error: `Upstream error: ${err.message}` }));
  });

  req.pipe(proxy);
});

server.listen(PORT, HOST, () => {
  console.log(`
╔══════════════════════════════════════════════════════╗
║         NIM CORS Proxy (Node) — Breaking Circuits    ║
╠══════════════════════════════════════════════════════╣
║  Proxy:   http://${HOST}:${PORT}
║  Target:  ${NIM_BASE}
║  Health:  http://${HOST}:${PORT}/health
╠══════════════════════════════════════════════════════╣
║  Point your app at http://${HOST}:${PORT}
║  instead of https://integrate.api.nvidia.com/v1
║  Ctrl+C to stop
╚══════════════════════════════════════════════════════╝
`);
});

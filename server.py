#!/usr/bin/env python3
"""
Zoth ASCII Magic Server (Port :8132)
Avant-Garde Image & 3D to TrueColor ASCII, Bayer Dither & SVG Server
Engineered by 1nc0gn30 (@1nc0gn30) • NullAI Platform
"""

import argparse
import http.server
from importlib.machinery import SourceFileLoader
import importlib.util
import json
import os
import socketserver
import sys
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(SCRIPT_DIR, "public")
CLI_PATH = os.path.join(SCRIPT_DIR, "bin", "zoth-ascii-magic")

VERSION = "2.8.0"

PRESETS = ("cyberBust", "liquidChrome", "torus4d", "merkaba", "datamosh", "radar", "sigil")
FORMATS = ("text", "html", "svg")
MIN_COLS = 8
MAX_COLS = 160

# Dynamically import CLI module
_spec = importlib.util.spec_from_loader("zoth_ascii_cli", SourceFileLoader("zoth_ascii_cli", CLI_PATH))
ascii_cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ascii_cli)

MODES = tuple(ascii_cli.RAMPS.keys())
TUBES = tuple(ascii_cli.PALETTES.keys())


def _is_local_origin(origin):
    """Loopback-only CORS echo (no wildcard anywhere)."""
    if not origin:
        return False
    try:
        host = urllib.parse.urlparse(origin).hostname or ""
    except Exception:
        return False
    return host in ("127.0.0.1", "localhost", "[::1]", "::1") or host.endswith(".zoth")


def _is_allowed_host(host_header, server_port):
    """Host allowlist: loopback + .zoth mDNS only."""
    if not host_header:
        return False
    host = host_header.split(":")[0].strip("[]").lower()
    return host in ("127.0.0.1", "localhost", "::1") or host.endswith(".zoth")


class ZothAsciiMagicHandler(http.server.SimpleHTTPRequestHandler):
    # Neutral banner (no interpreter fingerprint).
    server_version = "ZothAsciiMagic"
    sys_version = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PUBLIC_DIR, **kwargs)

    def _guard_host(self):
        if _is_allowed_host(self.headers.get("Host"), getattr(self.server, "port", 8132)):
            return True
        self._send_json(403, {"error": "forbidden"})
        return False

    def _cors_headers(self):
        origin = self.headers.get("Origin")
        if _is_local_origin(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def _security_headers(self, csp=None):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if csp:
            self.send_header("Content-Security-Policy", csp)

    _hardened = False

    def _mark_hardened(self):
        self._hardened = True

    def _send_json(self, code, payload, csp=None):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self._cors_headers()
        self._security_headers(csp)
        self._mark_hardened()
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, code, ctype, body, csp=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self._cors_headers()
        self._security_headers(csp)
        self._mark_hardened()
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # Static-file path also gets hardening headers (no CSP: page ships its own).
        if not self._hardened:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
        self._hardened = False
        super().end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path in ("/health", "/api/health"):
            if not self._guard_host():
                return
            self._send_json(200, {
                "status": "ok",
                "service": "zoth-ascii-magic",
                "version": VERSION,
                "port": getattr(self.server, "port", 8132),
                "mode": "standalone-sovereign",
                "quantizers": list(ascii_cli.RAMPS.keys()),
                "presets": list(PRESETS),
            })
            return

        if path == "/api/status":
            if not self._guard_host():
                return
            self._send_json(200, {
                "status": "online",
                "quantizers": list(ascii_cli.RAMPS.keys()),
                "palettes": list(ascii_cli.PALETTES.keys()),
                "presets": list(PRESETS),
                "free_open_access": True,
            })
            return

        if path == "/api/render":
            if not self._guard_host():
                return
            preset = query.get("preset", ["cyberBust"])[0]
            mode = query.get("mode", ["ascii"])[0]
            tube = query.get("tube", ["gold"])[0]
            format_type = query.get("format", ["text"])[0]
            no_edge = query.get("no_edge", ["0"])[0] in ("1", "true")
            no_color = query.get("no_color", ["0"])[0] in ("1", "true")

            # Enum validation first: unknown values are 400, never 500.
            if preset not in PRESETS:
                self._send_json(400, {"error": "unknown preset"})
                return
            if mode not in MODES:
                self._send_json(400, {"error": "unknown mode"})
                return
            if tube not in TUBES:
                self._send_json(400, {"error": "unknown tube"})
                return
            if format_type not in FORMATS:
                self._send_json(400, {"error": "unknown format"})
                return

            # Numeric validation + clamp (CPU-DoS guard): garbage is 400.
            try:
                cols = int(query.get("cols", [64])[0])
            except (ValueError, TypeError):
                self._send_json(400, {"error": "invalid cols"})
                return
            cols = max(MIN_COLS, min(MAX_COLS, cols))

            is_html = format_type == "html"
            is_svg = format_type == "svg"

            try:
                rendered = ascii_cli.render_matrix(
                    cols=cols,
                    mode=mode,
                    preset=preset,
                    image_path=None,
                    edge=not no_edge,
                    color=not no_color,
                    html=is_html,
                    svg=is_svg,
                    tube=tube,
                )
            except Exception:
                # Neutral 500: engine internals never leak to the wire.
                print(f"render failed preset={preset} mode={mode} tube={tube}", file=sys.stderr)
                self._send_json(500, {"error": "render failed"})
                return

            if is_svg:
                self._send_bytes(200, "image/svg+xml", rendered.encode("utf-8"))
            elif is_html:
                self._send_bytes(200, "text/html; charset=utf-8", rendered.encode("utf-8"),
                    csp="default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'")
            else:
                rows = max(14, int(cols * 0.48))
                self._send_json(200, {
                    "generator": "zoth-ascii-magic",
                    "preset": preset,
                    "mode": mode,
                    "tube": tube,
                    "cols": cols,
                    "rows": rows,
                    "output": rendered,
                })
            return

        if not self._guard_host():
            return
        return super().do_GET()

    def log_message(self, fmt, *args):
        sys.stderr.write("ascii-magic: %s\n" % (fmt % args))


class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(description="Zoth ASCII Magic Web Daemon")
    parser.add_argument("--version", action="version", version=f"zoth-ascii-magic {VERSION}")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8132, help="Port to bind (default: 8132)")
    parser.add_argument("--status", action="store_true", help="Print status manifest JSON and exit")
    parser.add_argument("--json", action="store_true", help="Emit JSON status payload and exit")
    args = parser.parse_args()

    if args.status or args.json:
        print(
            json.dumps(
                {
                    "tool": "zoth-ascii-magic",
                    "version": VERSION,
                    "status": "ready",
                    "host": args.host,
                    "port": args.port,
                    "local_url": f"http://{args.host}:{args.port}",
                    "studio_url": "https://zoth.nullai.tech/tools/zoth-ascii-magic",
                    "quantizers": list(ascii_cli.RAMPS.keys()),
                    "palettes": list(ascii_cli.PALETTES.keys()),
                    "presets": list(PRESETS),
                },
                indent=2,
            )
        )
        return

    server = ThreadingTCPServer((args.host, args.port), ZothAsciiMagicHandler)
    server.port = args.port
    print(f"Zoth ASCII Magic server running on http://{args.host}:{args.port} (serving {PUBLIC_DIR})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Zoth ASCII Magic server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

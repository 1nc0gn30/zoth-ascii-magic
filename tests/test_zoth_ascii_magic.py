import json
import os
import pathlib
import py_compile
import re
import subprocess
import sys
import threading
import urllib.request
import xml.etree.ElementTree as ET

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from server import ZothAsciiMagicHandler, ThreadingTCPServer, ascii_cli

STRIPE_COFFEE_URL = "https://buy.stripe.com/3cIfZg27PdKo2D64Ocfw40X"
SOLANA_TIP_ADDRESS = "GG2eQbVh8ut1BK6j1A2tz7pSySdLpD38BgyEhGcxdXoK"
ALL_PRESETS = ("cyberBust", "liquidChrome", "torus4d", "merkaba", "datamosh", "radar", "sigil")


def test_python_syntax_and_cli_help():
    for py_file in [REPO_ROOT / "server.py", REPO_ROOT / "bin" / "zoth-ascii-magic"]:
        py_compile.compile(str(py_file), doraise=True)

    cli = str(REPO_ROOT / "bin" / "zoth-ascii-magic")
    res_help = subprocess.run([cli, "--help"], capture_output=True, text=True)
    assert res_help.returncode == 0
    assert "zoth ascii magic" in res_help.stdout.lower()

    res_ver = subprocess.run([cli, "--version"], capture_output=True, text=True)
    assert res_ver.returncode == 0
    assert "2.8.0" in res_ver.stdout

    res_status = subprocess.run([cli, "--status"], capture_output=True, text=True)
    assert res_status.returncode == 0
    status_data = json.loads(res_status.stdout)
    assert status_data["tool"] == "zoth-ascii-magic"
    assert set(ALL_PRESETS).issubset(set(status_data["presets"]))

    res_json = subprocess.run(
        [cli, "--preset", "sigil", "--mode", "braille", "--cols", "24", "--no-color", "--json"],
        capture_output=True,
        text=True,
    )
    assert res_json.returncode == 0
    jdata = json.loads(res_json.stdout)
    assert jdata["generator"] == "zoth-ascii-magic"
    assert jdata["preset"] == "sigil"
    assert jdata["cols"] == 24

    srv_help = subprocess.run([sys.executable, str(REPO_ROOT / "server.py"), "--help"], capture_output=True, text=True)
    assert srv_help.returncode == 0
    srv_status = subprocess.run([sys.executable, str(REPO_ROOT / "server.py"), "--status"], capture_output=True, text=True)
    assert srv_status.returncode == 0
    assert json.loads(srv_status.stdout)["tool"] == "zoth-ascii-magic"


def test_bayer_matrices_and_eval_sdf_bounds():
    assert len(ascii_cli.BAYER_4X4) == 4
    assert all(len(row) == 4 and all(0.0 <= v < 1.0 for v in row) for row in ascii_cli.BAYER_4X4)

    assert len(ascii_cli.BAYER_8X8) == 8
    assert all(len(row) == 8 and all(0.0 <= v < 1.0 for v in row) for row in ascii_cli.BAYER_8X8)

    for preset in ALL_PRESETS:
        for nx, ny in ((0.0, 0.0), (-0.5, 0.5), (0.8, -0.4)):
            v, rgb = ascii_cli.eval_sdf(nx, ny, preset, time_t=0.5)
            assert 0.0 <= v <= 1.0
            assert len(rgb) == 3
            assert all(0 <= ch <= 255 for ch in rgb)


def test_generate_svg_escaping_and_structure():
    svg = ascii_cli.generate_svg(["A&B <C> \"D\""], cols=12, rows=1, tube_rgb=(212, 175, 55))
    assert svg.startswith("<svg ")
    assert svg.strip().endswith("</svg>")
    assert "&amp;" in svg
    assert "&lt;C&gt;" in svg
    assert "&quot;D&quot;" in svg
    assert "rgb(212,175,55)" in svg


@pytest.mark.parametrize("mode", list(ascii_cli.RAMPS.keys()))
def test_render_matrix_all_quantizer_modes(mode):
    out = ascii_cli.render_matrix(
        cols=24,
        mode=mode,
        preset="liquidChrome",
        image_path=None,
        edge=True,
        color=False,
        html=False,
        svg=False,
        tube="cyan",
    )
    lines = out.splitlines()
    assert len(lines) >= 14
    assert all(len(line) == 24 for line in lines)


def test_sdf_and_quantizers_braille_bayer_svg_html_ansi():
    out_svg = ascii_cli.render_matrix(
        cols=24, mode="bayer8", preset="merkaba", image_path=None,
        edge=True, color=False, html=False, svg=True, tube="gold",
    )
    assert "<svg " in out_svg and "</svg>" in out_svg

    out_html = ascii_cli.render_matrix(
        cols=20, mode="ascii", preset="radar", image_path=None,
        edge=False, color=False, html=True, svg=False, tube="emerald",
    )
    assert out_html.startswith("<pre ") and "</pre>" in out_html

    out_ansi = ascii_cli.render_matrix(
        cols=20, mode="bayer4", preset="datamosh", image_path=None,
        edge=False, color=True, html=False, svg=False, tube="neon",
    )
    assert "\x1b[38;2;" in out_ansi and "\x1b[0m" in out_ansi


def test_http_endpoints_health_status_and_render():
    httpd = ThreadingTCPServer(("127.0.0.1", 0), ZothAsciiMagicHandler)
    port = httpd.server_address[1]
    httpd.port = port
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        for ep in ("/health", "/api/health"):
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{ep}", timeout=5) as r:
                health = json.loads(r.read().decode())
                assert health["status"] == "ok"
                assert health["service"] == "zoth-ascii-magic"

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5) as r:
            st = json.loads(r.read().decode())
            assert st["status"] == "online"
            assert st["free_open_access"] is True

        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/render?preset=torus4d&mode=braille&cols=28&no_color=1",
            timeout=5,
        ) as r:
            rendered = json.loads(r.read().decode())
            assert rendered["generator"] == "zoth-ascii-magic"
            assert rendered["preset"] == "torus4d"
            assert rendered["cols"] == 28
            assert len(rendered["output"].splitlines()) >= 14

        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/render?preset=sigil&mode=bayer4&cols=20&format=svg",
            timeout=5,
        ) as r:
            assert "image/svg+xml" in r.headers.get("Content-Type", "")
            svg_body = r.read().decode()
            assert "<svg " in svg_body and "</svg>" in svg_body
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_production_guardrails():
    robots = (REPO_ROOT / "public" / "robots.txt").read_text(encoding="utf-8")
    for token in ("User-agent: *", "Googlebot", "GPTBot", "ClaudeBot", "PerplexityBot", "Sitemap:"):
        assert token in robots, f"Missing {token} in public/robots.txt"

    sitemap_xml = (REPO_ROOT / "public" / "sitemap.xml").read_text(encoding="utf-8")
    root = ET.fromstring(sitemap_xml)
    locs = [el.text for el in root.iter() if el.tag.endswith("loc") and el.text]
    assert len(locs) >= 1

    netlify = (REPO_ROOT / "netlify.toml").read_text(encoding="utf-8")
    assert 'publish = "public"' in netlify
    assert "X-Frame-Options" in netlify
    assert "X-Content-Type-Options" in netlify
    assert "Referrer-Policy" in netlify
    assert "index.html" in netlify

    html = (REPO_ROOT / "public" / "index.html").read_text(encoding="utf-8")
    ld_blocks = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S)
    assert len(ld_blocks) >= 1
    graph = json.loads(ld_blocks[0]).get("@graph", [])
    assert len(graph) >= 2
    types = []
    for node in graph:
        t = node.get("@type")
        types.extend(t if isinstance(t, list) else [t])
    assert "WebApplication" in types or "SoftwareApplication" in types
    assert "FAQPage" in types

    assert STRIPE_COFFEE_URL in html
    assert SOLANA_TIP_ADDRESS in html
    lower_html = html.lower()
    assert "depay" not in lower_html
    assert "license-modal" not in lower_html
    assert "paywall-modal" not in lower_html


def _spawn_guarded_server():
    httpd = ThreadingTCPServer(("127.0.0.1", 0), ZothAsciiMagicHandler)
    port = httpd.server_address[1]
    httpd.port = port
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def _get(port, path, headers=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def test_host_allowlist_blocks_evil_host():
    httpd, port = _spawn_guarded_server()
    try:
        code, _, _ = _get(port, "/health", {"Host": "evil.example.com"})
        assert code == 403
        code, _, _ = _get(port, "/api/render?preset=sigil", {"Host": "169.254.169.254"})
        assert code == 403
        code, _, _ = _get(port, "/", {"Host": "127.0.0.1:%d" % port})
        assert code == 200
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_cors_echoes_loopback_only():
    httpd, port = _spawn_guarded_server()
    try:
        _, headers, _ = _get(port, "/health", {"Origin": "http://127.0.0.1:3000"})
        assert headers.get("Access-Control-Allow-Origin") == "http://127.0.0.1:3000"
        assert headers.get("Vary") == "Origin"
        _, headers, _ = _get(port, "/health", {"Origin": "https://evil.example.com"})
        assert "Access-Control-Allow-Origin" not in headers
        _, headers, _ = _get(port, "/health")
        assert "Access-Control-Allow-Origin" not in headers
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_render_rejects_malformed_input_with_400():
    httpd, port = _spawn_guarded_server()
    try:
        for bad in ("preset=nope", "mode=nope", "tube=nope", "format=nope", "cols=abc"):
            code, _, body = _get(port, f"/api/render?{bad}")
            assert code == 400, bad
            assert "Traceback" not in body.decode()
        # Blank value = absent (parse_qs drops it) → default applies, 200.
        code, _, _ = _get(port, "/api/render?cols=")
        assert code == 200
        # Clamp, not error: absurd cols stay within the CPU budget.
        code, _, body = _get(port, "/api/render?preset=sigil&cols=99999")
        assert code == 200
        assert json.loads(body.decode())["cols"] == 160
        code, _, body = _get(port, "/api/render?preset=sigil&cols=1")
        assert code == 200
        assert json.loads(body.decode())["cols"] == 8
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_security_headers_and_neutral_banner():
    httpd, port = _spawn_guarded_server()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
            assert r.headers.get("X-Content-Type-Options") == "nosniff"
            assert r.headers.get("Referrer-Policy") == "no-referrer"
            assert "Python" not in r.headers.get("Server", "")
            assert "BaseHTTP" not in r.headers.get("Server", "")
        code, headers, _ = _get(port, "/api/render?preset=sigil&format=html")
        assert code == 200
        assert "frame-ancestors" in headers.get("Content-Security-Policy", "")
    finally:
        httpd.shutdown()
        httpd.server_close()

<div align="center">
  <img src="assets/hero-banner.svg" alt="Zoth ASCII Magic Studio Banner" width="100%" />
</div>

<div align="center">

# Zoth ASCII Magic Studio

Image, video, and 3D SDF input rendered to 24-bit TrueColor ASCII, Braille, Bayer dither, and SVG output.

[![Version](https://img.shields.io/badge/version-2.8.0-blue?style=flat-square)](server.py)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-3_stdlib-yellow?style=flat-square)](server.py)
[![Tests](https://img.shields.io/badge/tests-pytest-orange?style=flat-square)](tests/test_zoth_ascii_magic.py)

</div>

| Version | Local port | Quantizers | SDF presets |
| :--- | :--- | :--- | :--- |
| `2.8.0` | `127.0.0.1:8132` | `8` | `7` |

## 30-Second Quickstart

```bash
git clone https://github.com/1nc0gn30/zoth-ascii-magic.git
cd zoth-ascii-magic
python3 server.py --port 8132
```

Open `http://127.0.0.1:8132` in a browser. `Pillow` is optional and used only for `--image` rasterization in the CLI.

## What It Does

Zoth ASCII Magic Studio converts images, webcam/video feeds, and procedural 3D signed-distance-field (SDF) scenes into 24-bit TrueColor ANSI terminal streams, standalone HTML `<pre>` blocks, and vector SVGs.

- **8 glyph quantizers**: `ascii`, `braille` (Unicode `U+2800`), `bayer4` (4x4 ordered threshold matrix), `bayer8` (8x8 ordered threshold matrix), `blocks`, `katakana`, `newsprint`, `hex`.
- **Live webcam and video rasterization**: in-browser stream quantizer renders to ASCII, Braille, or Bayer matrices at 60fps with no server round-trip.
- **TrueColor ANSI script export**: output contains ANSI 24-bit sequences (`\x1b[38;2;…m`) for terminal playback.
- **Sobel directional edge contours**: per-cell horizontal (`Gx`) and vertical (`Gy`) luminance gradients above `0.34` map to `/`, `\`, `|`, `-` glyphs. Disable with `--no-edge` or `no_edge=1`.
- **7 SDF presets and 6 tube palettes**: presets `cyberBust`, `liquidChrome`, `torus4d`, `merkaba`, `datamosh`, `radar`, `sigil`; palettes `gold`, `amber`, `emerald`, `cyan`, `crimson`, `neon`.

## Request Flow

```mermaid
flowchart LR
    B[Browser workstation<br/>public/index.html] --> S[server.py<br/>127.0.0.1:8132]
    C[bin/zoth-ascii-magic CLI] --> S
    S --> R[/api/render<br/>preset mode tube cols/]
    R --> T[text ANSI]
    R --> H[HTML pre block]
    R --> V[SVG vector]
```

## CLI and API

| Command / endpoint | Description |
| :--- | :--- |
| `./bin/zoth-ascii-magic --help` | List CLI options |
| `./bin/zoth-ascii-magic --status` | Print status manifest JSON |
| `./bin/zoth-ascii-magic --version` | Print `2.8.0` |
| `./bin/zoth-ascii-magic --preset merkaba --mode braille --tube neon --cols 72` | Render SDF preset to ANSI text |
| `./bin/zoth-ascii-magic --image sample.png --mode ascii --cols 96` | Rasterize image file (requires Pillow) |
| `./bin/zoth-ascii-magic --preset torus4d --mode bayer8 --svg > torus4d.svg` | Write SVG vector output |
| `./bin/zoth-ascii-magic --preset sigil --mode katakana --html > sigil.html` | Write HTML `<pre>` output |
| `./bin/zoth-ascii-magic --preset cyberBust --mode braille --json` | Write JSON descriptor payload |
| `./bin/zoth-ascii-magic-tui --json` | TUI telemetry output (`--benchmark`, `--frames N` also supported) |
| `GET /health`, `GET /api/health` | Health check: `status`, `service`, version `2.8.0` |
| `GET /api/status` | Quantizers, palettes, presets, open-access status |
| `GET /api/render?preset=merkaba&mode=braille&tube=gold&cols=48&no_color=1` | Render matrix; params `preset`, `mode`, `tube`, `cols` (clamped 8-160), `no_edge=1`, `no_color=1`, `format=text\|html\|svg` |

```bash
curl -s "http://127.0.0.1:8132/api/render?preset=merkaba&mode=braille&tube=gold&cols=48&no_color=1" | jq .
```

## Verify

```bash
python3 -m pytest -q
python3 server.py --status --json
./bin/zoth-ascii-magic --preset merkaba --mode braille --cols 32 --json
```

<details>
<summary>Repository tree</summary>

```text
zoth-ascii-magic/
├── server.py                     # ThreadingTCPServer daemon and REST render API on 127.0.0.1:8132
├── bin/
│   ├── zoth-ascii-magic          # CLI synthesizer (SDF/image to ANSI, HTML, SVG, JSON)
│   └── zoth-ascii-magic-tui      # Braille sparkline TUI and latency benchmark
├── public/
│   └── index.html                # Client-side image/video/3D-to-ASCII workstation
├── electron/
│   └── main.cjs                  # Optional desktop shell wrapper
├── assets/
│   └── hero-banner.svg           # Banner asset rendered at the top of this file
├── tests/
│   └── test_zoth_ascii_magic.py  # Pytest suite for quantizers, SVG output, and HTTP endpoints
└── README.md
```

</details>

## Support

- **Buy Us a Coffee (Stripe)**: [https://buy.stripe.com/3cIfZg27PdKo2D64Ocfw40X](https://buy.stripe.com/3cIfZg27PdKo2D64Ocfw40X)
- **Solana Tip Address**: `GG2eQbVh8ut1BK6j1A2tz7pSySdLpD38BgyEhGcxdXoK`
- **Zoth Studio Dossier**: [https://zoth.nullai.tech/tools/zoth-ascii-magic](https://zoth.nullai.tech/tools/zoth-ascii-magic)
- **Repository**: [https://github.com/1nc0gn30/zoth-ascii-magic](https://github.com/1nc0gn30/zoth-ascii-magic)

## License

Released under the [MIT License](LICENSE). Engineered by **Neal Frazier Tech (@1nc0gn30)** • **NullAI Platform** ([GitHub](https://github.com/1nc0gn30/zoth-ascii-magic) · [https://nullai.tech](https://nullai.tech)).

"""Generate AURA's canonical seamless 3D curl-noise moving-dot orb branding & OS icons.

Outputs infinite-resolution SVG template, 1024x1024 HD PNG templates,
reproducible branding README, Windows multi-size ICO, Android legacy/adaptive
launcher icons, Android splash emblem, and compact client UI raster badge.
Zero orbital rings, zero cartoon faces, zero proprietary tools (100% FOSS Python + NumPy + Pillow).
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = ROOT / "assets" / "branding"
CLIENT_DIR = ROOT / "client"
WIN_ICO_PATH = CLIENT_DIR / "windows" / "runner" / "resources" / "app_icon.ico"
ANDROID_RES = CLIENT_DIR / "android" / "app" / "src" / "main" / "res"
CLIENT_BRAND_DIR = CLIENT_DIR / "assets" / "branding"

# Canonical 6-stop Purple / Black / White Neural Dot palette
NEURAL_STOPS = np.array(
    [
        [255, 255, 255],  # #FFFFFF Pure White Spark
        [237, 233, 254],  # #EDE9FE Soft Lavender
        [192, 132, 252],  # #C084FC Violet Glow
        [139, 92, 246],   # #8B5CF6 Electric Purple
        [91, 33, 182],    # #5B21B6 Deep Royal Violet
        [167, 139, 250],  # #A78BFA Neural Periwinkle
    ],
    dtype=np.float32,
)

VOID_BG = np.array([5.0, 4.0, 10.0], dtype=np.float32)       # #05040A OLED Void
VOID_CENTER = np.array([22.0, 14.0, 42.0], dtype=np.float32)  # #160E2A Deep Core Aura


def _sample_stops(u: float) -> tuple[int, int, int]:
    t = u % 1.0
    sc = t * len(NEURAL_STOPS)
    i0 = math.floor(sc) % len(NEURAL_STOPS)
    i1 = (i0 + 1) % len(NEURAL_STOPS)
    f = sc - math.floor(sc)
    rgb = NEURAL_STOPS[i0] * (1.0 - f) + NEURAL_STOPS[i1] * f
    return int(rgb[0]), int(rgb[1]), int(rgb[2])


def _curl_vel(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Divergence-free surface-tangent curl-noise velocity on unit sphere S²."""
    k1 = (2.6, 1.9, -2.1)
    k2 = (-1.8, 2.8, 1.7)
    k3 = (1.4, -1.6, 2.9)
    p1 = math.cos(k1[0] * x + k1[1] * y + k1[2] * z + 1.1)
    p2 = math.cos(k2[0] * x + k2[1] * y + k2[2] * z - 1.4)
    p3 = math.cos(k3[0] * x + k3[1] * y + k3[2] * z + 0.6)
    gx = 0.52 * p1 * k1[0] + 0.42 * p2 * k2[0] + 0.34 * p3 * k3[0]
    gy = 0.52 * p1 * k1[1] + 0.42 * p2 * k2[1] + 0.34 * p3 * k3[1]
    gz = 0.52 * p1 * k1[2] + 0.42 * p2 * k2[2] + 0.34 * p3 * k3[2]
    return (y * gz - z * gy, z * gx - x * gz, x * gy - y * gx)


def _norm3(x: float, y: float, z: float) -> tuple[float, float, float]:
    ln = max(1e-6, math.sqrt(x * x + y * y + z * z))
    return x / ln, y / ln, z / ln


def _generate_streamlines(count: int = 240, steps: int = 12) -> list[list[tuple[float, float, float]]]:
    golden = math.pi * (3.0 - math.sqrt(5.0))
    streams: list[list[tuple[float, float, float]]] = []
    dt = 0.042
    for i in range(count):
        y = 1.0 - (2.0 * (i + 0.5)) / count
        rad = math.sqrt(max(0.0, 1.0 - y * y))
        ang = i * golden
        px, py, pz = rad * math.cos(ang), y, rad * math.sin(ang)
        pts = [(px, py, pz)]
        for _ in range(steps):
            v1 = _curl_vel(px, py, pz)
            mx, my, mz = _norm3(px + 0.5 * dt * v1[0], py + 0.5 * dt * v1[1], pz + 0.5 * dt * v1[2])
            v2 = _curl_vel(mx, my, mz)
            px, py, pz = _norm3(px + dt * v2[0], py + dt * v2[1], pz + dt * v2[2])
            pts.append((px, py, pz))
        streams.append(pts)
    return streams


_STREAMS_240 = _generate_streamlines(240, 12)


def render_orb_rgba(
    size: int,
    *,
    framed: bool = True,
    corner_radius_ratio: float = 0.22,
    orb_scale: float = 0.64,
    supersample: int = 2,
) -> Image.Image:
    """Render crisp seamless 3D curl-noise Purple Neural dot-cloud orb."""
    render_size = max(16, size * supersample)
    coords = np.linspace(-1.0, 1.0, render_size, dtype=np.float32)
    gy, gx = np.meshgrid(coords, coords, indexing="ij")
    r = np.sqrt(gx * gx + gy * gy)

    canvas = np.zeros((render_size, render_size, 4), dtype=np.float32)
    if framed:
        aura = np.clip(1.0 - r * 0.92, 0.0, 1.0)[..., None] ** 1.6
        canvas[..., :3] = VOID_BG * (1.0 - aura) + VOID_CENTER * aura
        canvas[..., 3] = 1.0

    # Soft seamless inner core volumetric glow (strictly vanishes before edges)
    halo_falloff = np.clip(1.0 - r / max(orb_scale * 1.42, 0.2), 0.0, 1.0)
    halo_a = (halo_falloff ** 2.6) * (0.34 if framed else 0.26)
    halo_rgb = np.array([139.0, 92.0, 246.0], dtype=np.float32)
    ha = halo_a[..., None]
    canvas[..., :3] = np.clip(canvas[..., :3] * (1.0 - ha) + halo_rgb * ha, 0.0, 255.0)
    canvas[..., 3] = np.clip(canvas[..., 3] + halo_a * (1.0 - canvas[..., 3]), 0.0, 1.0)

    # Squircle mask for framed OS icon tiles
    if framed and corner_radius_ratio > 0:
        px_u = 2.0 / render_size
        he = 1.0 - corner_radius_ratio
        qx = np.maximum(np.abs(gx) - he, 0.0)
        qy = np.maximum(np.abs(gy) - he, 0.0)
        sq_d = np.sqrt(qx * qx + qy * qy) - corner_radius_ratio
        t = np.clip((sq_d + px_u) / (2.0 * px_u), 0.0, 1.0)
        mask = 1.0 - t * t * (3.0 - 2.0 * t)
        canvas[..., 3] *= mask

    base_img = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), mode="RGBA")
    overlay = Image.new("RGBA", (render_size, render_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")

    cx = render_size * 0.5
    cy = render_size * 0.5
    radius = render_size * 0.5 * orb_scale
    focal = 3.2
    stride = 3 if size <= 32 else (2 if size <= 64 else 1)

    projected = []
    for pts in _STREAMS_240[::stride]:
        hx, hy, hz = pts[-1]
        s = focal / (focal - hz * 0.72)
        projected.append((hz, s, pts))
    projected.sort(key=lambda item: item[0])

    for hz, _, pts in projected:
        depth = max(0.0, min(1.0, (hz + 1.0) * 0.5))
        fresnel = (1.0 - min(1.0, abs(hz))) ** 1.9
        hx, hy, _ = pts[-1]
        col = _sample_stops(hy * 0.35 + hx * 0.25 + fresnel * 0.35)
        alpha = int(min(255, max(16, (0.10 + 0.86 * (depth ** 1.45) + 0.24 * fresnel) * 255)))
        tail_w = max(1, round((0.004 + 0.005 * depth) * render_size))

        # Draw curved streamline tail segments
        seg_pts = []
        for px, py, pz in pts:
            ps = focal / (focal - pz * 0.72)
            seg_pts.append((cx + px * radius * ps, cy - py * radius * ps))
        for k in range(len(seg_pts) - 1):
            ta = int(alpha * (0.15 + 0.65 * (k / max(1, len(seg_pts) - 1))))
            draw.line([seg_pts[k], seg_pts[k + 1]], fill=(col[0], col[1], col[2], ta), width=tail_w)

        # Crisp specular leading dot head
        hr = max(1.2, (0.008 + 0.014 * depth + 0.005 * fresnel) * render_size)
        head_x, head_y = seg_pts[-1]
        if depth > 0.72 or fresnel > 0.66:
            fill = (255, 255, 255, min(255, int(alpha * 1.1)))
        else:
            fill = (col[0], col[1], col[2], alpha)
        draw.ellipse((head_x - hr, head_y - hr, head_x + hr, head_y + hr), fill=fill)

    combined = Image.alpha_composite(base_img, overlay)
    if supersample > 1:
        combined = combined.resize((size, size), Image.Resampling.LANCZOS)
    return combined


def write_master_svg(path: Path) -> None:
    """Write infinite-HD canonical 1024x1024 SVG template of the seamless 3D curl-noise dot orb."""
    cx = cy = 512.0
    radius = 328.0
    focal = 3.2
    projected = []
    for pts in _STREAMS_240:
        hz = pts[-1][2]
        projected.append((hz, pts))
    projected.sort(key=lambda item: item[0])

    elems: list[str] = []
    for hz, pts in projected:
        depth = max(0.0, min(1.0, (hz + 1.0) * 0.5))
        fresnel = (1.0 - min(1.0, abs(hz))) ** 1.9
        hx, hy, _ = pts[-1]
        r, g, b = _sample_stops(hy * 0.35 + hx * 0.25 + fresnel * 0.35)
        hex_col = f"#{r:02X}{g:02X}{b:02X}"
        alpha = min(1.0, 0.12 + 0.84 * (depth ** 1.45) + 0.22 * fresnel)
        d_cmds = []
        for idx, (px, py, pz) in enumerate(pts):
            ps = focal / (focal - pz * 0.72)
            sx = cx + px * radius * ps
            sy = cy - py * radius * ps
            d_cmds.append(f"{'M' if idx == 0 else 'L'}{sx:.1f},{sy:.1f}")
        elems.append(
            f'    <path d="{" ".join(d_cmds)}" fill="none" stroke="{hex_col}" '
            f'stroke-opacity="{alpha * 0.55:.2f}" stroke-width="{1.2 + 2.4 * depth:.2f}" stroke-linecap="round"/>'
        )
        ps_end = focal / (focal - hz * 0.72)
        ex = cx + hx * radius * ps_end
        ey = cy - hy * radius * ps_end
        hr = 3.2 + 5.8 * depth + 2.2 * fresnel
        h_col = "#FFFFFF" if (depth > 0.72 or fresnel > 0.66) else hex_col
        elems.append(
            f'    <circle cx="{ex:.1f}" cy="{ey:.1f}" r="{hr:.2f}" fill="{h_col}" fill-opacity="{min(1.0, alpha * 1.1):.2f}"/>'
        )

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024" role="img" aria-label="AURA Frameless Purple Neural Dot Orb">
  <defs>
    <radialGradient id="core-aura" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#EDE9FE" stop-opacity="0.22"/>
      <stop offset="40%" stop-color="#8B5CF6" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#8B5CF6" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Layer 1: Seamless Transparent Volumetric Inner Aura (zero border plate) -->
  <g id="core-glow">
    <circle cx="512" cy="512" r="420" fill="url(#core-aura)"/>
  </g>

  <!-- Layer 2: Z-Sorted 3D Curl-Noise Streamlines & Purple Neural Dot Cloud -->
  <g id="curl-dot-cloud">
{chr(10).join(elems)}
  </g>
</svg>
"""
    path.write_text(svg, encoding="utf-8", newline="\n")


def write_branding_readme(path: Path) -> None:
    content = """# AURA Branding & High-Definition Icon Template

Seamless **3D Curl-Noise Moving-Dot Orb** identity (zero external orbital rings, zero cartoon faces, zero clipping edges) rendered via divergence-free spherical advection (`v = p × ∇ψ`).

## Files & Usage

| File | Resolution / Format | Purpose |
| :--- | :--- | :--- |
| `aura_orb_template.svg` | `1024x1024` Vector SVG | Master editable template (`#bg-obsidian`, `#core-glow`, `#curl-dot-cloud`) |
| `aura_orb_1024.png` | `1024x1024` RGBA PNG | Obsidian-backed HD master mark (Store listings, docs, installers) |
| `aura_orb_foreground_1024.png` | `1024x1024` RGBA PNG | Transparent foreground orb inside the Android 66% adaptive safe zone |
| `aura_orb_128.png` | `128x128` RGBA PNG | Compact web / README / client badge |

## Canonical Purple Neural Palette

- **Purple / Black / White Neural Dots:** Void `#05040A`, Royal Violet `#5B21B6` → `#8B5CF6` → `#C084FC`, Lavender `#EDE9FE`, crisp `#FFFFFF` sparks.

Regenerate all templates, Windows `.ico`, and Android icons with:

```powershell
.\\backend\\.venv\\Scripts\\python.exe scripts\\generate_branding.py
```
"""
    path.write_text(content, encoding="utf-8", newline="\n")


def write_android_xml() -> None:
    colors_xml = ANDROID_RES / "values" / "colors.xml"
    colors_xml.parent.mkdir(parents=True, exist_ok=True)
    colors_xml.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="aura_obsidian_bg">#05040A</color>
</resources>
""",
        encoding="utf-8",
        newline="\n",
    )

    anydpi = ANDROID_RES / "mipmap-anydpi-v26" / "ic_launcher.xml"
    anydpi.parent.mkdir(parents=True, exist_ok=True)
    anydpi.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/aura_obsidian_bg" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
</adaptive-icon>
""",
        encoding="utf-8",
        newline="\n",
    )

    splash_xml = """<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:drawable="@color/aura_obsidian_bg" />
    <item>
        <bitmap
            android:gravity="center"
            android:src="@drawable/launch_orb" />
    </item>
</layer-list>
"""
    (ANDROID_RES / "drawable" / "launch_background.xml").write_text(
        splash_xml, encoding="utf-8", newline="\n"
    )
    (ANDROID_RES / "drawable-v21" / "launch_background.xml").write_text(
        splash_xml, encoding="utf-8", newline="\n"
    )


def generate_all() -> None:
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    CLIENT_BRAND_DIR.mkdir(parents=True, exist_ok=True)
    WIN_ICO_PATH.parent.mkdir(parents=True, exist_ok=True)

    write_master_svg(BRAND_DIR / "aura_orb_template.svg")
    write_branding_readme(BRAND_DIR / "README.md")

    render_orb_rgba(1024, framed=False, orb_scale=0.68).save(
        BRAND_DIR / "aura_orb_1024.png", format="PNG", optimize=True
    )
    render_orb_rgba(1024, framed=False, orb_scale=0.52).save(
        BRAND_DIR / "aura_orb_foreground_1024.png", format="PNG", optimize=True
    )
    badge_128 = render_orb_rgba(128, framed=False, orb_scale=0.72)
    badge_128.save(BRAND_DIR / "aura_orb_128.png", format="PNG", optimize=True)
    badge_128.save(CLIENT_BRAND_DIR / "aura_orb_128.png", format="PNG", optimize=True)

    ico_frames = [
        render_orb_rgba(
            sz,
            framed=False,
            orb_scale=0.76 if sz <= 32 else 0.70,
            supersample=4 if sz <= 32 else 2,
        )
        for sz in (256, 128, 64, 48, 32, 16)
    ]
    ico_frames[0].save(
        WIN_ICO_PATH,
        format="ICO",
        append_images=ico_frames[1:],
        sizes=[(sz, sz) for sz in (256, 128, 64, 48, 32, 16)],
    )

    android_densities = {
        "mdpi": (48, 108),
        "hdpi": (72, 162),
        "xhdpi": (96, 216),
        "xxhdpi": (144, 324),
        "xxxhdpi": (192, 432),
    }
    for density, (legacy_px, adaptive_px) in android_densities.items():
        mip_dir = ANDROID_RES / f"mipmap-{density}"
        mip_dir.mkdir(parents=True, exist_ok=True)
        render_orb_rgba(legacy_px, framed=False, orb_scale=0.72).save(
            mip_dir / "ic_launcher.png", format="PNG", optimize=True
        )
        render_orb_rgba(adaptive_px, framed=False, orb_scale=0.50).save(
            mip_dir / "ic_launcher_foreground.png", format="PNG", optimize=True
        )

    splash_dir = ANDROID_RES / "drawable-xxhdpi"
    splash_dir.mkdir(parents=True, exist_ok=True)
    render_orb_rgba(192, framed=False, orb_scale=0.64).save(
        splash_dir / "launch_orb.png", format="PNG", optimize=True
    )
    write_android_xml()


if __name__ == "__main__":
    generate_all()
    print("Generated seamless 3D curl-noise AURA branding templates and OS icons.")

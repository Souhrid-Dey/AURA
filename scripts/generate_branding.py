"""Generate AURA's canonical HD 2D pastel-rainbow talking orb branding & OS icons.

Outputs infinite-resolution SVG template, 1024x1024 HD PNG templates,
reproducible branding README, Windows multi-size ICO, Android legacy/adaptive
launcher icons, Android splash emblem, and compact client UI raster badge.
Zero external binaries or proprietary tools required (100% FOSS Python + NumPy + Pillow).
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = ROOT / "assets" / "branding"
CLIENT_DIR = ROOT / "client"
WIN_ICO_PATH = CLIENT_DIR / "windows" / "runner" / "resources" / "app_icon.ico"
ANDROID_RES = CLIENT_DIR / "android" / "app" / "src" / "main" / "res"
CLIENT_BRAND_DIR = CLIENT_DIR / "assets" / "branding"

# Canonical 6-stop Pastel Rainbow stops (clockwise around halo)
PASTEL_STOPS = np.array(
    [
        [255, 179, 217],  # #FFB3D9 Pastel Rose
        [255, 203, 164],  # #FFCBA4 Pastel Peach
        [255, 240, 168],  # #FFF0A8 Pastel Butter
        [184, 242, 198],  # #B8F2C6 Pastel Mint
        [168, 230, 255],  # #A8E6FF Pastel Sky
        [207, 175, 255],  # #CFAFFF Pastel Lavender
    ],
    dtype=np.float32,
)

OBSIDIAN_BG = np.array([9.0, 7.0, 16.0], dtype=np.float32)  # #090710
OBSIDIAN_CENTER = np.array([25.0, 17.0, 44.0], dtype=np.float32)  # #19112C
FACE_OUTLINE = np.array([28.0, 18.0, 56.0], dtype=np.float32)  # #1C1238


def _smoothstep(edge0: float | np.ndarray, edge1: float | np.ndarray, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / np.maximum(edge1 - edge0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _alpha_composite(dst: np.ndarray, rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Alpha-over compositing on float32 RGBA (0..255 RGB, 0..1 alpha)."""
    a = np.clip(alpha, 0.0, 1.0)[..., None]
    out = dst.copy()
    dst_a = out[..., 3:4]
    out_a = a + dst_a * (1.0 - a)
    safe_a = np.maximum(out_a, 1e-6)
    out[..., :3] = (rgb * a + out[..., :3] * dst_a * (1.0 - a)) / safe_a
    out[..., 3:4] = out_a
    return out


def _sample_pastel_rainbow(angle: np.ndarray) -> np.ndarray:
    """Smoothly wrap 6-stop pastel rainbow around normalized angle [-pi, pi]."""
    u = ((angle + math.pi * 0.65) % (2.0 * math.pi)) / (2.0 * math.pi)
    scaled = u * len(PASTEL_STOPS)
    idx0 = np.floor(scaled).astype(np.int32) % len(PASTEL_STOPS)
    idx1 = (idx0 + 1) % len(PASTEL_STOPS)
    frac = (scaled - np.floor(scaled))[..., None]
    frac_smooth = frac * frac * (3.0 - 2.0 * frac)
    return PASTEL_STOPS[idx0] * (1.0 - frac_smooth) + PASTEL_STOPS[idx1] * frac_smooth


def _sample_linear_pastel(coord: np.ndarray) -> np.ndarray:
    """Sample silky linear pastel rainbow gradient across [-1, 1] without center pinch."""
    u = np.clip((coord + 1.0) * 0.5, 0.0, 1.0)
    scaled = u * (len(PASTEL_STOPS) - 1)
    idx0 = np.clip(np.floor(scaled).astype(np.int32), 0, len(PASTEL_STOPS) - 2)
    idx1 = idx0 + 1
    frac = (scaled - idx0)[..., None]
    frac_smooth = frac * frac * (3.0 - 2.0 * frac)
    return PASTEL_STOPS[idx0] * (1.0 - frac_smooth) + PASTEL_STOPS[idx1] * frac_smooth


def _capsule_sdf(px: np.ndarray, py: np.ndarray, cx: float, cy: float, half_w: float, half_h: float) -> np.ndarray:
    dx = np.abs(px - cx)
    dy = np.maximum(np.abs(py - cy) - max(half_h - half_w, 0.0), 0.0)
    return np.sqrt(dx * dx + dy * dy) - half_w


def _wave_mouth_distance(
    px: np.ndarray,
    py: np.ndarray,
    orb_r: float,
    amplitude: float,
    samples: int = 96,
) -> np.ndarray:
    half_w = orb_r * 0.36
    mouth_y = orb_r * 0.255
    ts = np.linspace(0.0, 1.0, samples, dtype=np.float32)
    xs = -half_w + 2.0 * half_w * ts
    envelope = np.sin(ts * math.pi)
    ys = mouth_y + np.sin(ts * math.pi * 3.0) * amplitude * envelope

    min_d2 = np.full(px.shape, 1e9, dtype=np.float32)
    for i in range(samples - 1):
        ax, ay = xs[i], ys[i]
        bx, by = xs[i + 1], ys[i + 1]
        vx, vy = bx - ax, by - ay
        wx, wy = px - ax, py - ay
        denom = vx * vx + vy * vy + 1e-12
        t = np.clip((wx * vx + wy * vy) / denom, 0.0, 1.0)
        dx = px - (ax + t * vx)
        dy = py - (ay + t * vy)
        d2 = dx * dx + dy * dy
        min_d2 = np.minimum(min_d2, d2)
    return np.sqrt(min_d2)


def render_orb_rgba(
    size: int,
    *,
    framed: bool = True,
    corner_radius_ratio: float = 0.22,
    orb_scale: float = 0.56,
    show_rings: bool = True,
    supersample: int = 2,
) -> Image.Image:
    """Render crisp 2D pastel-rainbow talking orb via 2x supersampled math."""
    render_size = max(16, size * supersample)
    coords = np.linspace(-1.0, 1.0, render_size, dtype=np.float32)
    gy, gx = np.meshgrid(coords, coords, indexing="ij")
    r = np.sqrt(gx * gx + gy * gy)
    angle = np.arctan2(gy, gx)
    px_unit = 2.0 / render_size

    canvas = np.zeros((render_size, render_size, 4), dtype=np.float32)

    if framed:
        bg_glow = np.clip(1.0 - r * 0.85, 0.0, 1.0)[..., None]
        bg_rgb = OBSIDIAN_BG * (1.0 - bg_glow) + OBSIDIAN_CENTER * bg_glow
        canvas[..., :3] = bg_rgb
        canvas[..., 3] = 1.0

    orb_r = orb_scale
    rainbow_rgb = _sample_pastel_rainbow(angle)

    # 1. Soft pastel rainbow outer halo
    halo_r = orb_r * 1.52
    halo_falloff = np.clip(1.0 - np.maximum(r - orb_r * 0.78, 0.0) / (halo_r - orb_r * 0.78), 0.0, 1.0)
    halo_alpha = (halo_falloff ** 1.85) * (0.52 if framed else 0.44)
    canvas = _alpha_composite(canvas, rainbow_rgb, halo_alpha)

    # 2. Delicate geometric tilted orbital rings
    if show_rings:
        for tilt, rx_k, ry_k, ring_a in [
            (0.35, 1.40, 0.46, 0.52),
            (-0.44, 1.28, 0.40, 0.36),
        ]:
            ca, sa = math.cos(-tilt), math.sin(-tilt)
            rx = orb_r * rx_k
            ry = orb_r * ry_k
            ux = gx * ca - gy * sa
            uy = gx * sa + gy * ca
            norm_e = np.sqrt((ux / rx) ** 2 + (uy / ry) ** 2)
            grad_e = np.sqrt((ux / (rx * rx)) ** 2 + (uy / (ry * ry)) ** 2) + 1e-6
            ell_dist = np.abs(norm_e - 1.0) / grad_e
            ring_w = max(px_unit * 1.6, orb_r * 0.022)
            ring_alpha = (1.0 - _smoothstep(ring_w * 0.5, ring_w + px_unit * 1.5, ell_dist)) * ring_a
            ring_rgb = rainbow_rgb * 0.6 + np.array([255.0, 255.0, 255.0], dtype=np.float32) * 0.4
            canvas = _alpha_composite(canvas, ring_rgb, ring_alpha)

    # 3. Main 2D luminous pastel-rainbow sphere (silky diagonal gradient, zero center pinch)
    core_mask = 1.0 - _smoothstep(orb_r - px_unit * 1.5, orb_r + px_unit * 0.6, r)
    diag = (gx * 0.72 + gy * 0.68) / max(orb_r, 1e-4)
    core_pastel = _sample_linear_pastel(diag)
    hi_d = np.sqrt((gx + orb_r * 0.28) ** 2 + (gy + orb_r * 0.30) ** 2)
    hi_k = np.clip(1.0 - hi_d / (orb_r * 1.45), 0.0, 1.0)[..., None]
    edge_k = np.clip(r / orb_r, 0.0, 1.0)[..., None] ** 1.4

    core_rgb = (
        core_pastel * (0.90 + 0.10 * edge_k)
        + np.array([255.0, 250.0, 255.0], dtype=np.float32) * (0.20 * hi_k)
    )
    lower_shade = np.clip((gx + gy) / (2.0 * orb_r), 0.0, 1.0)[..., None] * edge_k * 0.16
    core_rgb = np.clip(core_rgb * (1.0 - lower_shade), 0.0, 255.0)
    canvas = _alpha_composite(canvas, core_rgb, core_mask)

    # Crisp pastel-white rim border
    rim_w = max(px_unit * 1.8, orb_r * 0.042)
    rim_dist = np.abs(r - (orb_r - rim_w * 0.35))
    rim_alpha = (1.0 - _smoothstep(rim_w * 0.45, rim_w + px_unit * 1.4, rim_dist)) * core_mask
    rim_rgb = rainbow_rgb * 0.55 + np.array([255.0, 255.0, 255.0], dtype=np.float32) * 0.45
    canvas = _alpha_composite(canvas, rim_rgb, rim_alpha * 0.92)

    # 4. Expressive geometric 2D talking orb eyes + harmonic wave mouth
    eye_y = -orb_r * 0.11
    eye_x = orb_r * 0.29
    eye_hw = orb_r * 0.082
    eye_hh = orb_r * 0.128

    left_eye_d = _capsule_sdf(gx, gy, -eye_x, eye_y, eye_hw, eye_hh)
    right_eye_d = _capsule_sdf(gx, gy, eye_x, eye_y, eye_hw, eye_hh)
    eyes_d = np.minimum(left_eye_d, right_eye_d)

    eye_outline_w = max(px_unit * 1.4, orb_r * 0.028)
    eye_outline_a = (1.0 - _smoothstep(eye_outline_w - px_unit, eye_outline_w + px_unit, eyes_d)) * 0.34
    canvas = _alpha_composite(canvas, FACE_OUTLINE, eye_outline_a)

    eyes_a = 1.0 - _smoothstep(-px_unit, px_unit, eyes_d)
    canvas = _alpha_composite(canvas, np.array([255.0, 255.0, 255.0], dtype=np.float32), eyes_a)

    mouth_dist = _wave_mouth_distance(gx, gy, orb_r, amplitude=orb_r * 0.11)
    mouth_r = max(px_unit * 2.1, orb_r * 0.056)
    mouth_out_r = mouth_r + max(px_unit * 1.4, orb_r * 0.028)
    mouth_out_a = (1.0 - _smoothstep(mouth_out_r - px_unit, mouth_out_r + px_unit, mouth_dist)) * 0.36
    canvas = _alpha_composite(canvas, FACE_OUTLINE, mouth_out_a)

    mouth_a = 1.0 - _smoothstep(mouth_r - px_unit, mouth_r + px_unit, mouth_dist)
    canvas = _alpha_composite(canvas, np.array([255.0, 255.0, 255.0], dtype=np.float32), mouth_a)

    # 5. Rounded-squircle alpha mask for standalone desktop/legacy icon tiles
    if framed and corner_radius_ratio > 0:
        half_ext = 1.0 - corner_radius_ratio
        qx = np.maximum(np.abs(gx) - half_ext, 0.0)
        qy = np.maximum(np.abs(gy) - half_ext, 0.0)
        sq_dist = np.sqrt(qx * qx + qy * qy) - corner_radius_ratio
        squircle_mask = 1.0 - _smoothstep(-px_unit * 1.5, px_unit * 1.5, sq_dist)
        canvas[..., 3] *= squircle_mask

    rgba_u8 = np.empty_like(canvas, dtype=np.uint8)
    rgba_u8[..., :3] = np.clip(np.round(canvas[..., :3]), 0, 255).astype(np.uint8)
    rgba_u8[..., 3] = np.clip(np.round(canvas[..., 3] * 255.0), 0, 255).astype(np.uint8)

    img = Image.fromarray(rgba_u8, mode="RGBA")
    if supersample > 1:
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    return img


def write_master_svg(path: Path) -> None:
    """Write infinite-HD canonical 1024x1024 vector template SVG for designers & future targets."""
    svg = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024" role="img" aria-label="AURA 2D Pastel Rainbow Talking Orb Template">
  <defs>
    <radialGradient id="obsidian-bg" cx="50%" cy="46%" r="68%">
      <stop offset="0%" stop-color="#19112C"/>
      <stop offset="100%" stop-color="#090710"/>
    </radialGradient>
    <linearGradient id="pastel-rainbow-core" x1="15%" y1="12%" x2="88%" y2="88%">
      <stop offset="0%" stop-color="#FFB3D9"/>
      <stop offset="22%" stop-color="#FFCBA4"/>
      <stop offset="44%" stop-color="#FFF0A8"/>
      <stop offset="64%" stop-color="#B8F2C6"/>
      <stop offset="82%" stop-color="#A8E6FF"/>
      <stop offset="100%" stop-color="#CFAFFF"/>
    </linearGradient>
    <linearGradient id="pastel-rainbow-ring" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#CFAFFF"/>
      <stop offset="30%" stop-color="#A8E6FF"/>
      <stop offset="55%" stop-color="#B8F2C6"/>
      <stop offset="78%" stop-color="#FFF0A8"/>
      <stop offset="100%" stop-color="#FFB3D9"/>
    </linearGradient>
    <radialGradient id="pearlescent-sheen" cx="35%" cy="32%" r="65%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.58"/>
      <stop offset="55%" stop-color="#F6F2FF" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#140C28" stop-opacity="0.18"/>
    </radialGradient>
    <radialGradient id="rainbow-halo" cx="50%" cy="50%" r="50%">
      <stop offset="45%" stop-color="#CFAFFF" stop-opacity="0.46"/>
      <stop offset="75%" stop-color="#A8E6FF" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#FFB3D9" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Layer 1: Obsidian Squircle App Icon Plate (remove or hide for transparent badges) -->
  <g id="bg-obsidian">
    <rect x="0" y="0" width="1024" height="1024" rx="224" fill="url(#obsidian-bg)"/>
  </g>

  <!-- Layer 2: Soft Pastel Holographic Halo -->
  <g id="pastel-rainbow-halo">
    <circle cx="512" cy="512" r="436" fill="url(#rainbow-halo)"/>
  </g>

  <!-- Layer 3: Tilted Geometric Wireframe Orbitals -->
  <g id="orbital-rings" fill="none" stroke-linecap="round">
    <ellipse cx="512" cy="512" rx="402" ry="132" transform="rotate(20 512 512)" stroke="url(#pastel-rainbow-ring)" stroke-opacity="0.55" stroke-width="10"/>
    <ellipse cx="512" cy="512" rx="368" ry="116" transform="rotate(-25 512 512)" stroke="#FFFFFF" stroke-opacity="0.34" stroke-width="8"/>
  </g>

  <!-- Layer 4: 2D Pastel Rainbow Talking Orb Core -->
  <g id="orb-body">
    <circle cx="512" cy="512" r="286" fill="url(#pastel-rainbow-core)"/>
    <circle cx="512" cy="512" r="286" fill="url(#pearlescent-sheen)"/>
    <circle cx="512" cy="512" r="280" fill="none" stroke="#FFFFFF" stroke-opacity="0.72" stroke-width="10"/>
  </g>

  <!-- Layer 5: Minimal Geometric Talking Expression (Eyes + Harmonic Wave Mouth) -->
  <g id="face-eyes">
    <rect x="404" y="440" width="52" height="82" rx="26" fill="#1C1238" fill-opacity="0.30"/>
    <rect x="568" y="440" width="52" height="82" rx="26" fill="#1C1238" fill-opacity="0.30"/>
    <rect x="408" y="442" width="44" height="76" rx="22" fill="#FFFFFF"/>
    <rect x="572" y="442" width="44" height="76" rx="22" fill="#FFFFFF"/>
  </g>
  <g id="face-mouth-wave" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M 408 584 Q 442 542 477 584 T 546 584 T 616 584" stroke="#1C1238" stroke-opacity="0.34" stroke-width="34"/>
    <path d="M 408 584 Q 442 542 477 584 T 546 584 T 616 584" stroke="#FFFFFF" stroke-width="24"/>
  </g>
</svg>
"""
    path.write_text(svg, encoding="utf-8", newline="\n")


def write_branding_readme(path: Path) -> None:
    content = """# AURA Branding & High-Definition Icon Template

Unified **2D Pastel Rainbow Talking Orb** identity designed for high clarity on both desktop/Android icons and smooth 60 FPS GPU shaders inside Flutter.

## Files & Usage

| File | Resolution / Format | Purpose |
| :--- | :--- | :--- |
| `aura_orb_template.svg` | `1024x1024` Vector SVG | Master editable template (named layers `#bg-obsidian`, `#pastel-rainbow-halo`, `#orbital-rings`, `#orb-body`, `#face-eyes`, `#face-mouth-wave`) |
| `aura_orb_1024.png` | `1024x1024` RGBA PNG | High-definition obsidian-backed master mark (Store listings, docs, desktop installers) |
| `aura_orb_foreground_1024.png` | `1024x1024` RGBA PNG | Transparent foreground orb centered inside the 66% safe zone |
| `aura_orb_128.png` | `128x128` RGBA PNG | Lightweight web/README/static preview asset |

## Pastel Rainbow & Obsidian Palette Tokens

- **Obsidian Canvas:** `#090710` (base) / `#19112C` (inner glow)
- **Pastel Rainbow Stops:**
  - Rose: `#FFB3D9`
  - Peach: `#FFCBA4`
  - Butter: `#FFF0A8`
  - Mint: `#B8F2C6`
  - Sky: `#A8E6FF`
  - Lavender: `#CFAFFF`
- **Talking Face Accents:** Crisp `#FFFFFF` capsules and 3-crest wave backed by `34%` `#1C1238` contrast halo.

## Performance Principle

- **OS Launchers (`.ico` & Android `mipmap-*`)**: Pre-rendered downsampled bitmaps from 2x supersampled math via `scripts/generate_branding.py`.
- **In-App UI & Animations (`AuraHologramOrb`)**: Drawn directly in Flutter using GPU vector shaders (`SweepGradient` + `RadialGradient` in `CustomPainter`) with zero `1024x1024` texture uploads or slow CPU Gaussian blur filters.

To regenerate all templates, `.ico`, Android adaptive layers, and splash drawables:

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
    <color name="aura_obsidian_bg">#090710</color>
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

    # 1. Canonical HD vector & raster templates
    write_master_svg(BRAND_DIR / "aura_orb_template.svg")
    write_branding_readme(BRAND_DIR / "README.md")

    master_hd = render_orb_rgba(1024, framed=True, corner_radius_ratio=0.22, orb_scale=0.56, show_rings=True)
    master_hd.save(BRAND_DIR / "aura_orb_1024.png", format="PNG", optimize=True)

    fg_hd = render_orb_rgba(1024, framed=False, orb_scale=0.44, show_rings=True)
    fg_hd.save(BRAND_DIR / "aura_orb_foreground_1024.png", format="PNG", optimize=True)

    badge_128 = render_orb_rgba(128, framed=True, corner_radius_ratio=0.24, orb_scale=0.58, show_rings=True)
    badge_128.save(BRAND_DIR / "aura_orb_128.png", format="PNG", optimize=True)
    badge_128.save(CLIENT_BRAND_DIR / "aura_orb_128.png", format="PNG", optimize=True)

    # 2. Windows multi-size ICO (clean simplified silhouette below 48px for sharp taskbar clarity)
    ico_frames = []
    for sz in (256, 128, 64, 48, 32, 16):
        ico_frames.append(
            render_orb_rgba(
                sz,
                framed=True,
                corner_radius_ratio=0.22,
                orb_scale=0.60 if sz <= 32 else 0.56,
                show_rings=sz >= 48,
                supersample=4 if sz <= 32 else 2,
            )
        )
    ico_frames[0].save(
        WIN_ICO_PATH,
        format="ICO",
        append_images=ico_frames[1:],
        sizes=[(sz, sz) for sz in (256, 128, 64, 48, 32, 16)],
    )

    # 3. Android legacy launcher mipmaps (48..192) & adaptive foreground mipmaps (108..432)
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
        render_orb_rgba(
            legacy_px,
            framed=True,
            corner_radius_ratio=0.24,
            orb_scale=0.58,
            show_rings=legacy_px >= 72,
            supersample=2,
        ).save(mip_dir / "ic_launcher.png", format="PNG", optimize=True)

        # Adaptive safe zone: orb scale 0.44 keeps all elements well within center 66%
        render_orb_rgba(
            adaptive_px,
            framed=False,
            orb_scale=0.44,
            show_rings=True,
            supersample=2,
        ).save(mip_dir / "ic_launcher_foreground.png", format="PNG", optimize=True)

    # 4. Android splash drawable + adaptive XML
    splash_dir = ANDROID_RES / "drawable-xxhdpi"
    splash_dir.mkdir(parents=True, exist_ok=True)
    render_orb_rgba(
        192,
        framed=False,
        orb_scale=0.56,
        show_rings=True,
        supersample=2,
    ).save(splash_dir / "launch_orb.png", format="PNG", optimize=True)
    write_android_xml()


if __name__ == "__main__":
    generate_all()
    print("Generated AURA branding templates, Windows ICO, and Android icons successfully.")

"""Generate AURA's seamless 6-second looping Purple Neural orb GIF.

Faithfully mirrors `client/lib/features/chat/hologram_orb.dart` (`230` particles,
`11`-point trail, RK2 spherical curl-noise advection `v = p x grad(psi)`, additive
glow blending) cycling:
  Idle (1.5s) -> Listen (1.5s) -> Think (1.5s) -> Speak (1.5s) -> Idle.

100% FOSS (Python + NumPy + Pillow). Zero copyrighted assets or weights.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_GIF = ROOT / "assets" / "branding" / "aura_orb_states.gif"
OUT_WEBP = ROOT / "assets" / "branding" / "aura_orb_states.webp"

# Canonical Purple / Black / White Neural Dot palette from OrbPalette.neuralStops
NEURAL_STOPS = np.array(
    [
        [255.0, 255.0, 255.0],  # #FFFFFF
        [237.0, 233.0, 254.0],  # #EDE9FE
        [192.0, 132.0, 252.0],  # #C084FC
        [139.0, 92.0, 246.0],   # #8B5CF6
        [91.0, 33.0, 182.0],    # #5B21B6
        [167.0, 139.0, 250.0],  # #A78BFA
        [255.0, 255.0, 255.0],  # #FFFFFF
    ],
    dtype=np.float32,
)

VOID_BG = np.array([5.0, 4.0, 10.0], dtype=np.float32)  # #05040A


def _sample_stops(u: float) -> tuple[float, float, float]:
    t = u % 1.0
    sc = t * (len(NEURAL_STOPS) - 1)
    i0 = math.floor(sc)
    i1 = min(len(NEURAL_STOPS) - 1, i0 + 1)
    f = sc - i0
    rgb = NEURAL_STOPS[i0] * (1.0 - f) + NEURAL_STOPS[i1] * f
    return float(rgb[0]), float(rgb[1]), float(rgb[2])


def _curl_vel(
    x: np.ndarray, y: np.ndarray, z: np.ndarray, t: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized divergence-free surface-tangent curl-noise velocity on S^2."""
    w = 0.45
    s1 = math.sin(t * 0.55 * w)
    c1 = math.cos(t * 0.48 * w)
    p1 = np.cos(2.6 * x + 1.9 * y - 2.1 * z + s1 * 2.2)
    p2 = np.cos(-1.8 * x + 2.8 * y + 1.7 * z - c1 * 2.5)
    p3 = np.cos(1.4 * x - 1.6 * y + 2.9 * z + t * 0.42 * w)
    gx = 0.52 * p1 * 2.6 - 0.42 * p2 * 1.8 + 0.34 * p3 * 1.4
    gy = 0.52 * p1 * 1.9 + 0.42 * p2 * 2.8 - 0.34 * p3 * 1.6
    gz = -0.52 * p1 * 2.1 + 0.42 * p2 * 1.7 + 0.34 * p3 * 2.9
    return (y * gz - z * gy, z * gx - x * gz, x * gy - y * gx)


def _norm3(
    x: np.ndarray, y: np.ndarray, z: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    ln = np.maximum(1e-6, np.sqrt(x * x + y * y + z * z))
    return x / ln, y / ln, z / ln


def _state_at(t_sec: float) -> tuple[str, float]:
    """Return `(state_name, simulated_audio_level)` over a 6.0s 4-state cycle."""
    phase = t_sec % 6.0
    if phase < 1.5:
        return "IDLE", 0.0
    if phase < 3.0:
        u = phase - 1.5
        lvl = 0.32 + 0.28 * (0.5 + 0.5 * math.sin(u * 7.5)) * (0.65 + 0.35 * math.sin(u * 3.1))
        return "LISTEN", lvl
    if phase < 4.5:
        return "THINK", 0.0
    u = phase - 4.5
    lvl = (
        0.48
        + 0.34 * abs(math.sin(u * 10.5)) * (0.55 + 0.45 * math.sin(u * 4.7 + 0.6))
        + 0.14 * math.sin(u * 21.0)
    )
    return "SPEAK", max(0.0, min(1.0, lvl))


def _load_label_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _make_circle_mask(size: int, margin: float = 0.015) -> np.ndarray:
    coords = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    gy, gx = np.meshgrid(coords, coords, indexing="ij")
    r = np.sqrt(gx * gx + gy * gy)
    edge = 1.0 - margin
    px = 2.0 / size
    t = np.clip((r - (edge - px)) / (2.0 * px), 0.0, 1.0)
    return 1.0 - t * t * (3.0 - 2.0 * t)


def _render_frame(
    *,
    size: int,
    px: np.ndarray,
    py: np.ndarray,
    pz: np.ndarray,
    tx: np.ndarray,
    ty: np.ndarray,
    tz: np.ndarray,
    rsx: np.ndarray,
    rsy: np.ndarray,
    rsz: np.ndarray,
    age: np.ndarray,
    life: np.ndarray,
    time_sec: float,
    w_listen: float,
    w_think: float,
    w_speak: float,
    audio_level: float,
    state_label: str,
    label_font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    rr_glow: np.ndarray,
    rr_badge: np.ndarray,
    circle_mask: np.ndarray,
) -> np.ndarray:
    """Render one RGB float32 frame `[size, size, 3]` with additive glow + rounded circle."""
    w_idle = max(0.0, min(1.0, 1.0 - w_listen - w_think - w_speak))
    act = audio_level * min(1.0, w_speak + w_listen)

    cx = size * 0.5
    bob = math.sin(time_sec * 1.15) * (size * 0.013)
    orb_cy = size * 0.48 + bob

    state_scale = (
        1.0 * w_idle
        + (1.08 + act * 0.06) * w_listen
        + 0.87 * w_think
        + (1.02 + act * 0.05) * w_speak
    )
    # Slightly higher inner core halo so bloom & sparks pop on OLED dark disc
    base_r = size * 0.285 * state_scale

    # Additive core volumetric glow fading to zero well before canvas edges
    glow_mul = 1.28 * w_idle + 1.56 * w_listen + 1.28 * w_think + 1.62 * w_speak
    core_r = min(size * 0.48, base_r * glow_mul)
    ga = (
        0.16 * w_idle
        + (0.28 + act * 0.14) * w_listen
        + 0.18 * w_think
        + (0.31 + act * 0.16) * w_speak
    )

    canvas = np.empty((size, size, 3), dtype=np.float32)
    canvas[...] = VOID_BG

    # Subtle outer vignette glow matching OLED Purple Neural identity
    dx_norm = rr_glow
    norm_r = np.clip(1.0 - dx_norm / max(core_r / (size * 0.5), 0.15), 0.0, 1.0)
    halo_a = (norm_r**2.2) * ga
    # Slight cyan tint during Listen, bright violet during Speak/Idle/Think
    halo_rgb = np.array(
        [
            188.0 * (1.0 - 0.35 * w_listen) + 120.0 * (0.35 * w_listen),
            124.0 * (1.0 - 0.45 * w_listen) + 218.0 * (0.45 * w_listen),
            252.0,
        ],
        dtype=np.float32,
    )
    canvas += halo_a[..., None] * halo_rgb

    # Projection camera matching _CurlOrbPainter
    yaw = time_sec * 0.14
    tilt = 0.28 + math.sin(time_sec * 0.35) * 0.10
    cyw, syw = math.cos(yaw), math.sin(yaw)
    ct, st = math.cos(tilt), math.sin(tilt)
    focal = 3.2

    def project(
        ux: np.ndarray, uy: np.ndarray, uz: np.ndarray, rm: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        x = ux * rm
        y = uy * rm
        z = uz * rm
        x1 = x * cyw + z * syw
        z1 = -x * syw + z * cyw
        y1 = y * ct - z1 * st
        z2 = y * st + z1 * ct
        s = focal / (focal - z2 * 0.72)
        return cx + x1 * base_r * s, orb_cy - y1 * base_r * s, z2

    n = len(px)
    idx = np.arange(n, dtype=np.float32)
    qx = px.copy()
    qy = py.copy()
    qz = pz.copy()
    rm = np.ones(n, dtype=np.float32)
    spark = np.zeros(n, dtype=bool)

    if w_speak > 0.01:
        irreg = (
            np.sin(qy * 8.2 - time_sec * 7.4 + qx * 2.1) * 0.45
            + np.cos(qx * 6.5 + qz * 5.8 + time_sec * 5.1) * 0.35
            + np.sin((qx - qy + qz) * 9.0 + time_sec * 9.2) * 0.20
        )
        rm += (0.04 + act * 0.17) * irreg * w_speak

    if w_think > 0.01:
        drift = 0.35 + 0.55 * (0.5 + 0.5 * np.sin(time_sec * 2.8 + idx * 1.1))
        tx_t = px * drift + np.sin(time_sec * 4.2 + rsx * 10.0) * 0.26
        ty_t = py * drift + np.cos(time_sec * 3.7 + rsy * 10.0) * 0.26
        tz_t = pz * drift + np.sin(time_sec * 4.9 + rsz * 10.0) * 0.26
        qx = qx + (tx_t - qx) * w_think
        qy = qy + (ty_t - qy) * w_think
        qz = qz + (tz_t - qz) * w_think
        spark = (w_think > 0.35) & (np.sin(time_sec * 14.0 + idx * 3.7) > 0.88)

    hx, hy, hz = project(qx, qy, qz, rm)
    lf = np.sin(np.clip(age / life, 0.0, 1.0) * math.pi)
    order = np.argsort(hz)
    trail_fade = max(0.0, min(1.0, 1.0 - w_think))

    # Draw trails and luminous dots on separate layers for optical additive bloom
    trail_img = Image.new("RGB", (size, size), (0, 0, 0))
    trail_draw = ImageDraw.Draw(trail_img, "RGB")
    dot_img = Image.new("RGB", (size, size), (0, 0, 0))
    dot_draw = ImageDraw.Draw(dot_img, "RGB")

    # Pre-project trails once if visible
    t_sx = t_sy = None
    if trail_fade > 0.04:
        rm_b = rm[:, None]
        t_sx, t_sy, _ = project(tx, ty, tz, rm_b)

    scale_px = size / 320.0
    for i in order:
        depth = max(0.0, min(1.0, (float(hz[i]) + 1.1) / 2.2))
        fresnel = (1.0 - min(1.0, abs(float(hz[i])))) ** 1.9
        col_u = depth * 0.55 + fresnel * 0.45 + time_sec * 0.05
        cr, cg, cb = _sample_stops(col_u)
        alpha = min(
            1.0,
            max(0.0, (0.09 + 0.88 * (depth**1.45) + 0.28 * fresnel) * float(lf[i])),
        )
        if alpha < 0.025:
            continue

        if t_sx is not None and t_sy is not None:
            pts = list(zip(t_sx[i].tolist(), t_sy[i].tolist(), strict=False))
            n_pts = len(pts)
            s1 = max(2, n_pts // 3)
            s2 = max(s1 + 1, (2 * n_pts) // 3)
            tw_head = max(1, round((0.80 + 0.95 * depth) * scale_px))
            tw_mid = max(1, round((0.55 + 0.65 * depth) * scale_px))
            tw_tail = max(1, round(0.45 * scale_px))
            for seg, frac, tw in (
                (pts[:s1], 0.62, tw_head),
                (pts[s1 - 1 : s2], 0.36, tw_mid),
                (pts[s2 - 1 :], 0.16, tw_tail),
            ):
                if len(seg) >= 2:
                    ta = min(0.90, alpha * frac * trail_fade)
                    trail_draw.line(
                        seg,
                        fill=(int(cr * ta), int(cg * ta), int(cb * ta)),
                        width=tw,
                    )

        base_dot = (0.78 + 1.38 * depth + 0.42 * fresnel) * scale_px
        hr = max(0.85 * scale_px, base_dot * (1.72 if spark[i] else (1.0 + act * 0.20)))
        white_hot = bool(spark[i]) or depth > 0.72 or fresnel > 0.68
        if white_hot:
            wa = min(1.0, alpha * (1.28 if spark[i] else 1.12))
            col_dot = (int(255 * wa), int(250 * wa), int(255 * wa))
        else:
            col_dot = (int(cr * alpha), int(cg * alpha), int(cb * alpha))
        px_i, py_i = float(hx[i]), float(hy[i])
        dot_draw.ellipse((px_i - hr, py_i - hr, px_i + hr, py_i + hr), fill=col_dot)

    dot_bloom_soft = dot_img.filter(ImageFilter.GaussianBlur(radius=size * 0.011))
    dot_bloom_tight = dot_img.filter(ImageFilter.GaussianBlur(radius=size * 0.004))
    trail_bloom = trail_img.filter(ImageFilter.GaussianBlur(radius=size * 0.004))

    canvas = np.clip(
        canvas
        + np.asarray(trail_img, dtype=np.float32) * 0.90
        + np.asarray(trail_bloom, dtype=np.float32) * 0.55
        + np.asarray(dot_img, dtype=np.float32) * 0.95
        + np.asarray(dot_bloom_tight, dtype=np.float32) * 0.95
        + np.asarray(dot_bloom_soft, dtype=np.float32) * 0.70,
        0.0,
        255.0,
    )
    frame_img = Image.fromarray(canvas.astype(np.uint8), mode="RGB")

    # Subtle minimal state caption at bottom edge
    label_draw = ImageDraw.Draw(frame_img, "RGBA")
    accent_rgb = (
        (112, 248, 255) if state_label == "LISTEN"
        else (216, 180, 254) if state_label == "SPEAK"
        else (196, 181, 253)
    )
    bbox = label_draw.textbbox((0, 0), state_label, font=label_font)
    lw = bbox[2] - bbox[0]
    lx = (size - lw) * 0.5
    ly = size * 0.875
    label_draw.text((lx, ly), state_label, font=label_font, fill=(*accent_rgb, 215))

    # Borderless obsidian circle badge (zero outer radar ring)
    arr = np.asarray(frame_img, dtype=np.float32)
    # Very faint inner edge vignette only (zero hard line)
    edge_vig = np.clip((rr_badge - 0.82) / 0.17, 0.0, 1.0)
    arr = arr * (1.0 - 0.25 * edge_vig[..., None]) + VOID_BG * (0.25 * edge_vig[..., None])
    return arr * circle_mask[..., None] + VOID_BG * (1.0 - circle_mask[..., None])


def _render_loop_frames(
    *,
    final_size: int,
    supersample: int,
    fps: int,
    duration_sec: float,
    preview_dir: Path | None = None,
) -> list[Image.Image]:
    n_particles = 230
    trail_len = max(12, round(fps * 0.55))
    render_size = final_size * supersample
    dt = 1.0 / fps
    n_frames = round(duration_sec * fps)
    warmup_frames = round(1.2 * fps)
    crossfade_frames = max(4, round(0.45 * fps))  # smooth loop seam back into Idle

    golden = math.pi * (3.0 - math.sqrt(5.0))
    idx = np.arange(n_particles, dtype=np.float32)
    hy = 1.0 - (2.0 * (idx + 0.5)) / n_particles
    rad = np.sqrt(np.maximum(0.0, 1.0 - hy * hy))
    ang = idx * golden
    hx = rad * np.cos(ang)
    hz = rad * np.sin(ang)

    px, py, pz = hx.copy(), hy.copy(), hz.copy()
    rsx = np.sin(idx * 12.98)
    rsy = np.cos(idx * 78.23)
    rsz = np.sin(idx * 39.42)
    age = idx / float(n_particles)
    life = 0.75 + ((idx * 73) % 100) / 140.0
    tx = np.repeat(hx[:, None], trail_len, axis=1)
    ty = np.repeat(hy[:, None], trail_len, axis=1)
    tz = np.repeat(hz[:, None], trail_len, axis=1)

    coords = np.linspace(-1.0, 1.0, render_size, dtype=np.float32)
    gy_g, gx_g = np.meshgrid(coords, coords, indexing="ij")
    rr_glow = np.sqrt(gx_g * gx_g + (gy_g + 0.04) ** 2)
    rr_badge = np.sqrt(gx_g * gx_g + gy_g * gy_g)
    circle_mask = _make_circle_mask(render_size)
    label_font = _load_label_font(round(render_size * 0.042))

    w_listen = w_think = w_speak = smoothed_audio = 0.0
    t_sim = 0.0

    def step(target_state: str, target_audio: float) -> None:
        nonlocal t_sim, w_listen, w_think, w_speak, smoothed_audio, px, py, pz
        t_sim += dt
        alpha = 0.40 if target_audio > smoothed_audio else 0.14
        smoothed_audio += (target_audio - smoothed_audio) * alpha
        blend_k = 1.0 - math.exp(-dt * 5.2)
        w_listen += ((1.0 if target_state == "LISTEN" else 0.0) - w_listen) * blend_k
        w_think += ((1.0 if target_state == "THINK" else 0.0) - w_think) * blend_k
        w_speak += ((1.0 if target_state == "SPEAK" else 0.0) - w_speak) * blend_k
        w_idle = max(0.0, min(1.0, 1.0 - w_listen - w_think - w_speak))

        speed_mul = (
            0.16 * w_idle
            + 0.26 * w_listen
            + 0.55 * w_think
            + (0.34 + smoothed_audio * 0.25) * w_speak
        )
        h = dt * speed_mul
        age[:] += dt * 0.12
        reset_mask = age > life
        if np.any(reset_mask):
            px[reset_mask] = hx[reset_mask]
            py[reset_mask] = hy[reset_mask]
            pz[reset_mask] = hz[reset_mask]
            age[reset_mask] = 0.0
            tx[reset_mask, :] = hx[reset_mask, None]
            ty[reset_mask, :] = hy[reset_mask, None]
            tz[reset_mask, :] = hz[reset_mask, None]

        v1x, v1y, v1z = _curl_vel(px, py, pz, t_sim)
        mx, my, mz = _norm3(px + 0.5 * h * v1x, py + 0.5 * h * v1y, pz + 0.5 * h * v1z)
        v2x, v2y, v2z = _curl_vel(mx, my, mz, t_sim)
        px, py, pz = _norm3(px + h * v2x, py + h * v2y, pz + h * v2z)
        tx[:, 1:] = tx[:, :-1]
        ty[:, 1:] = ty[:, :-1]
        tz[:, 1:] = tz[:, :-1]
        tx[:, 0] = px
        ty[:, 0] = py
        tz[:, 0] = pz

    # Warm up trails so Frame 0 already looks lush and full
    for _ in range(warmup_frames):
        step("IDLE", 0.0)

    raw_frames: list[np.ndarray] = []
    # Capture extra crossfade tail in Idle so the end blends smoothly back to Frame 0
    for f_idx in range(n_frames + crossfade_frames):
        if f_idx < n_frames:
            st, lvl = _state_at(f_idx * dt)
        else:
            st, lvl = "IDLE", 0.0
        step(st, lvl)
        arr = _render_frame(
            size=render_size,
            px=px,
            py=py,
            pz=pz,
            tx=tx,
            ty=ty,
            tz=tz,
            rsx=rsx,
            rsy=rsy,
            rsz=rsz,
            age=age,
            life=life,
            time_sec=t_sim,
            w_listen=w_listen,
            w_think=w_think,
            w_speak=w_speak,
            audio_level=smoothed_audio,
            state_label=st,
            label_font=label_font,
            rr_glow=rr_glow,
            rr_badge=rr_badge,
            circle_mask=circle_mask,
        )
        raw_frames.append(arr)

    # Blend the tail frames cleanly into the head frames for a seamless loop
    loop_frames: list[Image.Image] = []
    for i in range(n_frames):
        arr = raw_frames[i]
        if i < crossfade_frames:
            tail = raw_frames[n_frames + i]
            alpha = 1.0 - (i + 1) / (crossfade_frames + 1)
            arr = arr * (1.0 - alpha) + tail * alpha
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
        im = im.resize((final_size, final_size), Image.Resampling.LANCZOS)
        loop_frames.append(im)

    if preview_dir is not None:
        preview_dir.mkdir(parents=True, exist_ok=True)
        for label, sec in (("idle", 0.7), ("listen", 2.2), ("think", 3.7), ("speak", 5.2)):
            idx_p = min(n_frames - 1, round(sec * fps))
            loop_frames[idx_p].save(preview_dir / f"orb_state_{label}.png")

    return loop_frames


def generate_webp(
    out_path: Path = OUT_WEBP,
    *,
    final_size: int = 240,
    supersample: int = 2,
    fps: int = 25,
    duration_sec: float = 6.0,
    quality: int = 65,
    preview_dir: Path | None = None,
) -> Path:
    """Write a smooth 24-bit + 8-bit anti-aliased animated WebP (`loop=0`)."""
    rgb_frames = _render_loop_frames(
        final_size=final_size,
        supersample=supersample,
        fps=fps,
        duration_sec=duration_sec,
        preview_dir=preview_dir,
    )
    # Smooth anti-aliased 8-bit circular alpha at final resolution
    alpha_hi = (_make_circle_mask(final_size * supersample) * 255.0).clip(0, 255).astype(np.uint8)
    alpha_mask = Image.fromarray(alpha_hi, mode="L").resize(
        (final_size, final_size), Image.Resampling.LANCZOS
    )
    rgba_frames = []
    for fr in rgb_frames:
        rf = fr.convert("RGBA")
        rf.putalpha(alpha_mask)
        rgba_frames.append(rf)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    rgba_frames[0].save(
        out_path,
        format="WEBP",
        save_all=True,
        append_images=rgba_frames[1:],
        duration=round(1000 / fps),
        loop=0,
        lossless=False,
        quality=quality,
        method=6,
    )
    return out_path


def generate_gif(
    out_path: Path = OUT_GIF,
    *,
    final_size: int = 208,
    supersample: int = 2,
    fps: int = 10,
    duration_sec: float = 6.0,
    palette_colors: int = 31,
    preview_dir: Path | None = None,
) -> Path:
    loop_frames = _render_loop_frames(
        final_size=final_size,
        supersample=supersample,
        fps=fps,
        duration_sec=duration_sec,
        preview_dir=preview_dir,
    )
    n_frames = len(loop_frames)

    # Shared adaptive palette across all 4 states (no FS noise, index 255 = transparent)
    strip = Image.new("RGB", (final_size * 4, final_size))
    for k, sec in enumerate((0.7, 2.2, 3.7, 5.2)):
        strip.paste(loop_frames[min(n_frames - 1, round(sec * fps))], (k * final_size, 0))
    pal_img = strip.quantize(colors=palette_colors, method=Image.Quantize.MEDIANCUT)
    pal_entries = pal_img.getpalette() or []
    full_pal = [0, 0, 0] * 256
    full_pal[: len(pal_entries)] = pal_entries
    pal_img_t = Image.new("P", (1, 1))
    pal_img_t.putpalette(full_pal)

    # Hard circular alpha mask at final output resolution (1-bit GIF transparency)
    c_final = np.linspace(-1.0, 1.0, final_size, dtype=np.float32)
    gy_f, gx_f = np.meshgrid(c_final, c_final, indexing="ij")
    outside_circle = np.sqrt(gx_f * gx_f + gy_f * gy_f) > 0.985

    # Collapse dark background jitter into temporal delta index 255 (disposal=1)
    # while always updating bright moving particles/trails so zero ghosting occurs.
    q_frames: list[Image.Image] = []
    prev_q: np.ndarray | None = None
    for fr in loop_frames:
        qf = fr.quantize(palette=pal_img_t, dither=Image.Dither.NONE)
        q_arr = np.asarray(qf, dtype=np.uint8).copy()
        q_arr[outside_circle] = 255
        if prev_q is None:
            out_q = q_arr
            prev_q = q_arr.copy()
        else:
            same = q_arr == prev_q
            out_q = q_arr.copy()
            out_q[same] = 255
            upd = ~same
            prev_q[upd] = q_arr[upd]
        qi = Image.fromarray(out_q, mode="P")
        qi.putpalette(full_pal)
        q_frames.append(qi)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    q_frames[0].save(
        out_path,
        save_all=True,
        append_images=q_frames[1:],
        duration=round(1000 / fps),
        loop=0,
        optimize=False,
        disposal=1,
        transparency=255,
    )
    return out_path


if __name__ == "__main__":
    result = generate_webp(preview_dir=None)
    print(f"Wrote {result} ({result.stat().st_size / 1024:.1f} KB)")

"""Verify AURA's generated branding templates and multi-platform app icons."""

from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


def test_hd_templates_exist_and_valid_dimensions() -> None:
    svg_path = ROOT / "assets" / "branding" / "aura_orb_template.svg"
    assert svg_path.is_file()
    svg_text = svg_path.read_text(encoding="utf-8")
    assert 'viewBox="0 0 1024 1024"' in svg_text
    assert 'id="curl-dot-cloud"' in svg_text
    assert 'id="core-glow"' in svg_text
    assert 'id="bg-obsidian"' not in svg_text
    assert 'id="face-mouth-wave"' not in svg_text
    assert 'id="orbital-rings"' not in svg_text
    assert "#8B5CF6" in svg_text
    assert "#FFB3D9" not in svg_text

    for rel, expected_size in [
        ("assets/branding/aura_orb_1024.png", (1024, 1024)),
        ("assets/branding/aura_orb_foreground_1024.png", (1024, 1024)),
        ("assets/branding/aura_orb_128.png", (128, 128)),
        ("client/assets/branding/aura_orb_128.png", (128, 128)),
    ]:
        p = ROOT / rel
        assert p.is_file(), f"Missing {rel}"
        with Image.open(p) as im:
            assert im.size == expected_size
            assert im.mode == "RGBA"


def test_windows_ico_has_multisize_frames() -> None:
    ico_path = ROOT / "client" / "windows" / "runner" / "resources" / "app_icon.ico"
    assert ico_path.is_file()
    data = ico_path.read_bytes()
    reserved, icon_type, count = struct.unpack_from("<HHH", data, 0)
    assert reserved == 0
    assert icon_type == 1
    assert count == 6


def test_android_legacy_adaptive_and_splash_icons_present() -> None:
    res = ROOT / "client" / "android" / "app" / "src" / "main" / "res"
    assert (res / "values" / "colors.xml").is_file()
    assert (res / "mipmap-anydpi-v26" / "ic_launcher.xml").is_file()
    assert (res / "drawable-xxhdpi" / "launch_orb.png").is_file()
    for density, legacy_sz in [
        ("mdpi", 48),
        ("hdpi", 72),
        ("xhdpi", 96),
        ("xxhdpi", 144),
        ("xxxhdpi", 192),
    ]:
        with Image.open(res / f"mipmap-{density}" / "ic_launcher.png") as im:
            assert im.size == (legacy_sz, legacy_sz)
        assert (res / f"mipmap-{density}" / "ic_launcher_foreground.png").is_file()

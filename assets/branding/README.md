# AURA Branding & High-Definition Icon Template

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
.\backend\.venv\Scripts\python.exe scripts\generate_branding.py
```

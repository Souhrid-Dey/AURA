# A.U.R.A Branding & High-Definition Icon Template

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
.\backend\.venv\Scripts\python.exe scripts\generate_branding.py
```

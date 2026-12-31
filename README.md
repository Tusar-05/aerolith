# Aerolith — the island keeps its own weather

A floating island field house in live WebGL. Orbit the island, click a landmark to step closer, then change the hour from first light through amber hour to starfall. Everything was modelled and rendered in Blender, then exported to a single GLB for the browser.

## Quick start

```bash
cd aerolith/site
python3 -m http.server 4173
# open http://127.0.0.1:4173
```

No build step, no bundler, no dependencies beyond the three static Three.js files vendored in `assets/vendor/three/`.

## What you see

- **Hero scene** — full-viewport WebGL canvas with the island, airship, cloud sea and dynamic sky
- **Weather dial** — three moods: *First light* (cool pale morning), *Amber hour* (golden sunset), *Starfall* (indigo night with lanterns, crystals, moon and stars)
- **Hotspot markers** — four named places on the island; click one to fly the camera in and read a blurb
- **Place card** — slides in on the right with the place name and description; “Back to the whole island” returns to the home view
- **Drift toggle** — slow auto-rotation when you’re not inspecting a place
- **Keyboard shortcuts** — `1` / `2` / `3` switch mood; `Tab` and arrows navigate the dial
- **Reduced-motion support** — respects `prefers-reduced-motion` (disables drift and all easing)
- **Responsive** — desktop (16:9) and mobile (portrait) camera framings derived from the Blender cameras

## Project structure

```
aerolith/
├── blender/
│   ├── al_build.py         # builds the full scene (geometry, materials, lights, cameras)
│   ├── al_common.py        # helpers, terrain math, procedural materials, camera utils
│   ├── al_landmarks.py     # houses, orchard, water, stair, well, mast, airship, islets
│   ├── al_parts.py         # trees, pines, bushes, flowers, blobs
│   ├── al_moods.py         # three weather presets (sky, lights, emissive, points)
│   ├── al_render.py        # CLI renderer for baked Cycles images (hero + detail + notes)
│   ├── al_export_glb.py    # flattens procedural materials → solid colours, exports GLB
│   ├── aerolith.blend      # current .blend file
│   └── scene_meta.json     # anchor points + camera specs (for hotspot coordinates)
├── renders/
│   ├── raw/                # final Cycles PNGs (hero 2400×160, details 1100×144, notes 620×464)
│   └── preview/            # low-res iteration renders
└── site/
    ├── index.html          # single-page app
    ├── assets/
    │   ├── css/styles.css  # all styling (design tokens, mood variables, responsive)
    │   ├── js/scene.js     # Three.js scene: GLTFLoader, OrbitControls, sky shader, lights, mood interpolation
    │   ├── fonts/          # local woff2 (Instrument Serif, Manrope, DM Mono)
    │   ├── models/aerolith.glb  # 5.8 MB, ~230k tris after decimation
    │   ├── img/favicon.svg
    │   └── vendor/three/   # three.module.min.js + GLTFLoader, OrbitControls, BufferGeometryUtils
    └── scripts/            # (empty, reserved for future tooling)
```

## Blender pipeline (how the assets were made)

All geometry, materials, lighting and cameras are authored in Python — no manual clicks in the UI. The scripts are idempotent: `blender -b --factory-startup -P blender/al_build.py` rebuilds `aerolith.blend` from scratch in ~1 second.

### Core scripts

| Script | Responsibility |
|--------|----------------|
| `al_common.py` | Terrain math (`RX=10.6`, `RY=8.2`, `TH_LIP=-1.975`), 40+ procedural Principled BSDF materials (rock, soil, grass, plaster, roof, water, foliage, clouds, emissive), camera utility `make_camera` (stores aspect as object props), `screen_ray` for world-space UV placement |
| `al_parts.py` | Primitive builders (`add_rod`, `add_sphere`, `add_cyl`, `tube_object`, `add_blob`), organic generators (`make_tree`, `make_pine`, `make_bush`, `make_flower`) |
| `al_landmarks.py` | Nine-room Lantern House, Hanging Orchard (11 lanterns + fruit), Long Stair (21 steps, handrail, diving deck, rope ladder), Star Well (armillary + glow), river/pond/waterfall/bridge/stepping stones, path lanterns, mast + moored airship, three floating islets |
| `al_moods.py` | Three moods: `first-light`, `amber-hour`, `starfall`. Each defines sky gradient stops, world strength, exposure, key/rim/fill lights, point-light energies, emissive multipliers, cloud/moon/sun disc positions. `apply_mood()` drives Cycles nodes live. |
| `al_build.py` | Assembles everything: island mesh (144×42 rings, grass/soil/rock vertex groups), hanging crags, 22 vines with leaves, crystal clusters, ground cover (280 tufts, ~86 flowers, boulders), cloud sea (5 rows + accents + horizon bank), birds, stars (1050 points), meteors, moon/sun discs, light rig, 10 cameras (hero desktop/mobile, 4 detail, 3 field-note). Writes `scene_meta.json`. |
| `al_render.py` | Headless batch renderer. Presets: `final` (full res), `final_hero`, `final_rest`, `hero_preview`, `rest_preview`, `desktop_preview`, `all_preview`. Per-camera sky-prop UV placement (`SKY_POS`). |
| `al_export_glb.py` | Flattens every procedural material to a single base colour + optional emissive, keeps the same mesh topology, decimates cloud sea to 13%, drops camera-only collections (Sky, Stars, Fireflies), merges meshes by material (~1700 draw calls → ~40), exports GLB. |

### Rebuilding everything

```bash
cd aerolith/blender
# 1. Rebuild the .blend and metadata
blender -b --factory-startup -P al_build.py

# 2. Render final Cycles images (optional, for the baked-image hero approach)
blender -b aerolith.blend -P al_render.py -- --preset final

# 3. Export the WebGL GLB
blender -b aerolith.blend -P al_export_glb.py -- ../site/assets/models/aerolith.glb
```

The GLB is ~5.8 MB, ~230k triangles. All materials are solid colours (no textures) so the browser can drive emissive intensity live for the three moods.

## Web scene (how it works in the browser)

`scene.js` loads the GLB, merges meshes by material, then builds a minimal live rig:

- **Sky dome** — custom shader with horizon/mid/zenith/haze stops, sun/moon glow and disc, interpolated per mood
- **Hemisphere light** — sky/ground colours + intensity per mood
- **Key + rim directional lights** — colour, intensity, direction per mood; key casts PCFSoft shadows
- **Four point lights** — house, orchard, well, stair deck; energies driven by mood
- **Stars** — 1100 points on a 470-unit sphere, additive, opacity = mood.stars
- **Meteors** — three periodic streaks on the sky dome, only visible in starfall
- **Fireflies** — 64 animated points near the orchard, additive, opacity = mood.fireflies
- **Environment map** — PMREM from an equirectangular canvas generated from the current sky gradient, refreshed when the mood settles
- **Mood interpolation** — all colours, intensities, directions, fog, exposure, env intensity, emissive multipliers and point energies ease with `1 - exp(-dt * 3.1)` so switches feel fluid
- **Camera** — `OrbitControls` with damping, auto-rotate when not focused, min/max distance, polar limits. Home position derived from Blender `CAM_Hero_Desktop` / `CAM_Hero_Mobile` with responsive FOV logic.
- **Hotspots** — world anchors from `scene_meta.json` projected each frame; labels hide behind camera or off-screen.
- **Place focus** — flies to a hand-tuned view per landmark, shows the place card, disables drift.
- **Reduced motion** — `matchMedia('(prefers-reduced-motion: reduce)')` disables drift, all CSS transitions/animations, and camera easing.

### Mood data (in `scene.js`)

Each mood is a plain object with:

```js
{
  line: 'UI ticker text',
  sky: { horizon, mid, zenith, haze, sunDir, glowColor, glow, disc },
  fog: { color, near, far },
  hemi: { sky, ground, intensity },
  key: { color, intensity, dir },
  rim: { color, intensity, dir },
  exposure, envIntensity,
  emissive: { window, lamp, lantern, crystal, well, waterfall, spark, star },
  points: { house, orchard, well, deck },
  clouds: { color, intensity },
  stars, fireflies
}
```

Changing the mood updates the URL (`?mood=starfall`) so a reload reproduces the scene.

## Verified in headless Chromium (Playwright)

| Scenario | Result |
|----------|--------|
| Desktop 1440×900, initial load | Ready in ~800 ms, WebGL via SwiftShader |
| Mood switch (amber → starfall → first-light) | Smooth cross-fade, ticker updates, URL sync |
| Hotspot click → place card → back | Camera flies in/out, card animates, drift pauses/resumes |
| Keyboard `1`/`2`/`3` | Mood changes, dial focus follows |
| Mobile 375×667 | Portrait framing, touch/drag works, hotspots project |
| `prefers-reduced-motion: reduce` | Drift off, all easing disabled, instant mood apply |

## Design notes

- **Typography** — Instrument Serif (display, regular/italic), Manrope (body/UI, 400–700), DM Mono (small data only). All local woff2.
- **Palette** — Abyss `#0C2A2B`, Mist `#E8F0EA`, Lichen `#97AC7B`, Apricot `#F2A55E`, Brass `#D6B36E`.
- **Motion** — Cubic-bezier `.22, .8, .24, 1` for all eases; auto-rotate 0.32 rad/s; fly-to arcs with `sin(π·t)` lift.
- **No SaaS defaults** — no rounded card grids, no all-caps eyebrows, no numbered location dots, no fade-up-on-every-section, no middle-dot meta strings.
- **Accessibility** — focus-visible outlines, ARIA roles on dial (radiogroup), hotspots (buttons with `aria-pressed`), skip link, reduced-motion respected, colour contrast checked in all three moods.

## Demo disclaimer

This is a **static front-end demo**. The “Plan a passage” booking flow, field-note dialogs and any commerce UI shown in the original spec are **not implemented** — the live scene is the deliverable. No backend, no payment, no persistence.

## Credits

- Modelled and rendered in **Blender 5.3** (Cycles, OPTIX on RTX 5060 8 GB)
- Live viewer: **Three.js r170** (ES modules, importmap)
- Fonts: **Instrument Serif**, **Manrope**, **DM Mono** (Google Fonts, self-hosted)
- Sky shader, mood system, camera logic: custom, no external libraries

## License

MIT — do whatever you want with the code and assets. Attribution appreciated but not required.
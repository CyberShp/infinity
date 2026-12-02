# Infinity Workspace Engineering Rules

## 1. Architecture & Runtime Modes
- The simulator runs in two modes: HTTP static server (`npm start` / `server.js` allowlisting `/sim`, `/game`, `/assets`, `/src`) and direct offline `file://` opening (`index.html`, `sim/index.html`, `sim/world25d/asset_studio.html`).
- Classic non-module browser scripts attach to `window.INFINITY`. Any update to `.glb` models or modular kits under `sim/assets/` must regenerate `sim/assets/bundles/heavy_ink_embedded_assets.js` via `python3 tools/blender_pipeline/pack_embedded_glb_bundle.py` and bump cache-busters consistently across `sim/world25d/heavy_ink_3d.js`, `index.html`, `sim/index.html`, and `sim/world25d/asset_studio.html`.

## 2. 2.5D Heavy-Ink 3D Asset & Rigging Pipeline
- **Organic Characters**: Never author humanoid character bodies via procedural BMesh primitives. Generate organic character meshes from clean A-pose / multiview concept sheets (`design/art_bible/assets/<actor>_apose.png` or `design/characters/<actor>/`) via either:
  - **Tripo Studio MCP** (preferred for bespoke characters & organic props; invoke through `~/.local/bin/codex-worker` using `gpt-6.2-sol` — standalone `codex` / `gpt-6.2-astra` is unsupported on the ChatGPT account — using `tripo_image_to_model` / `tripo_multiview_to_model` + `tripo_rig_model` + `tripo_export_model`), or
  - **TokenHub** (`node tools/tokenhub_pipeline/run_tokenhub_actors.mjs run`, `hy-3d-3.6` + `hy-3d-rigging`, requiring Godot 4 via `PATH`, `GODOT_BIN`, or `/Applications/Godot.app` for FBX rig conversion).
- **Cloud Billing Guard (TokenHub & Tripo)**: Both TokenHub (`run-props` / `run`) and Tripo Studio MCP (`tripo_*_to_model`, `tripo_rig_model`, `tripo_remesh_model`, `tripo_retarget_model`, `tripo_generate_multiview_images`, etc.) consume paid credits (and Tripo Studio MCP exposes no balance query). Never submit cloud generation, rigging, or retargeting tasks without explicit user approval of target roster and count; unapproved sessions are restricted to read-only inspection (`tripo_list_*` / `tripo_get_*`).
- **No Raw Cloud GLBs in Production (Mandatory Headless Blender Pass)**: Raw Tripo or TokenHub GLBs must land in git-ignored staging directories (`assets_inbox/tripo/`, `assets_inbox/tokenhub/`, `godot/assets/b2_props/cloud/`, or `design/b2_platform_assets/models_meta/raw_glbs/`) and **must pass through the coordinator-run headless Blender pipeline** (`tools/blender_pipeline/assemble_tokenhub_actors.py` / `build_rigged_actors.py` or B2 normalizers) before promotion to `sim/assets/models/` or `godot/assets/`. Never drop raw cloud rigged GLBs directly into Godot or 2.5D runtime paths (breaks `Player/Skeleton3D` paths, `RightHandSocket`/`LeftHandSocket`, UAL 10-clip timestamps, `1.76m`/`Y=0`/`+Z` normalization, non-Draco Three.js loading, and CI guards).
- **Hand & Weapon Grip Invariants**: Retargeting between A-pose/T-pose character meshes and T-pose motion libraries must preserve full 3-axis orthonormal wrist alignment (swing + signed axial roll with forearm twist sharing), palmar socket offsets (`RightHandSocket` / `LeftHandSocket`), and animated finger-curl deformation bones.
- **macOS Blender Execution**: Run `/Applications/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python ...` from the Antigravity coordinator shell, never inside `codex-worker`'s `sandbox-exec` (which aborts Metal `MTLDevice` initialization).

## 3. Verification & Visual Sign-Off
- Keep all automated tests zero-disk-mutation (`PYTHONDONTWRITEBYTECODE=1`, no `os.tmpdir()` writes) so `codex-review` can execute them inside its read-only sandbox:
  - `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/blender_pipeline -p test_retarget_math.py -v`
  - `node --test sim/world25d/*.test.mjs`
  - `npm run build`
- For any 3D actor, weapon grip, shader, or scene layout change, inspect `sim/world25d/asset_studio.html` in `28% 细节特写` (`closeup`) via the `browser` subagent and verify the captured PNGs directly with `read_file` before delivery.

## 4. Godot 4.6 B2 Vertical Slice & Asset Pipeline
- **Engine & Render Backend**: The primary playable B2 Station Zero vertical slice lives in `godot/` and targets Godot 4.6.3 (Metal 4.0 Forward+ on macOS), booting into the native Pixel-Perfect 2D scene (`res://scenes/station_journey.tscn`, `480×300` logical pixel world integer `3×` scaled to `1440×900` with `NEAREST` filtering, OpenGL tangent normal maps, `PointLight2D` dynamic colored lighting, and clipped wet-puddle reflections). The compact inspection duel at `res://scenes/main_pixel_2d.tscn` uses a `720×450` logical canvas at integer `2×` to `1440×900`. The prior 3D slice is archived at `res://scenes/archive_3d/station_zero_3d.tscn`. Run `/Applications/Godot.app/Contents/MacOS/Godot` from the coordinator shell (never inside `codex-worker`'s `sandbox-exec` for GUI/Metal captures).
- **2D Pixel Asset Pipeline (Primary)**:
  - Deterministic pixel art, OpenGL tangent normal maps (`*_n.png`), emission glow masks (`*_e.png`), and `godot/assets/pixel_2d/manifest.json` are generated via `PYTHONDONTWRITEBYTECODE=1 python3 tools/pixel_pipeline/build_b2_pixel_assets.py` (with zero-disk-mutation guard `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/pixel_pipeline -p test_pixel_pipeline.py -v`).
  - The full station uses the `pixel-2to1-assets` ruler. A square metre is a `32×16` diamond, vertical heights use `20 px/m`, and placed scenery anchors to the nearest footprint corner. Rebuild its ground, props and native-size cast with `tools/pixel_pipeline/build_station_ground.py`, `build_station_scenery.py` and `build_station_cast.py` after rebuilding the shared pixel assets.
- **3D Architectural & Asset Pipeline (Archived 3D Slice / Web 2.5D)**:
  - Author bespoke architectural props (`C01`–`C11`) and characters from turnaround / A-pose sheets (`design/b2_platform_assets/turnarounds/`, `design/characters/`) and detail crops (`design/b2_platform_assets/crops/`) using Blender 5.2 scripts in `tools/b2_blender_builders/`, approved Tripo Studio MCP tasks (via `codex-worker`), or approved TokenHub `hy-3d-3.6` tasks, then normalize via headless Blender and promote final `.glb` assets into `godot/assets/b2_props/active/` or `godot/assets/models/`.
  - Keep `godot/.godot/`, auto-extracted `.glb` PNGs under `godot/assets/b2_props/active/`, A/B staging copies (`blender/`, `cloud/`), `assets_inbox/tripo/`, `design/b2_platform_assets/models_meta/raw_glbs/`, and regenerable `tools/b2_blender_builders/textures/` git-ignored; run `/Applications/Godot.app/Contents/MacOS/Godot --headless --path godot --import` after fresh checkout or asset updates.
  - Strip all presigned download URLs (`q-signature=`, `X-Amz-Signature=`, Tripo temporary asset/export tokens) from committed `*.json` metadata under `design/` before committing.
- **Audio, Capture & Verification Invariants**:
  - Compute WAV loop endpoints via `SfxSynth.compute_loop_end(wav)` (`roundi(wav.get_length() * float(wav.mix_rate))`) on a duplicated stream so Godot 4.6 QOA-compressed imports loop at the full track duration.
  - Write capture PNGs and JSON reports through `AtomicFileWriter.write_exclusive_bytes()` (post-close byte-length verification + OS-native exclusive hard-link publish) paired with directory lock files so captures never overwrite existing files.
  - Zero-disk-mutation Godot guard commands:
    - `/Applications/Godot.app/Contents/MacOS/Godot --headless --path godot --script res://tests/test_pixel_2d.gd`
    - `/Applications/Godot.app/Contents/MacOS/Godot --headless --path godot --script res://tests/test_combat_math.gd`
    - `/Applications/Godot.app/Contents/MacOS/Godot --headless --fixed-fps 60 --path godot --script res://tests/test_station_journey.gd`
  - Visual verification command (inspect each captured station view before delivery):
    - `/Applications/Godot.app/Contents/MacOS/Godot --path godot -- --verify-capture <fresh_output_dir>`

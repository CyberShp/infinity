# Infinity Workspace Engineering Rules

## 1. Architecture & Runtime Modes
- The simulator runs in two modes: HTTP static server (`npm start` / `server.js` allowlisting `/sim`, `/game`, `/assets`, `/src`) and direct offline `file://` opening (`index.html`, `sim/index.html`, `sim/world25d/asset_studio.html`).
- Classic non-module browser scripts attach to `window.INFINITY`. Any update to `.glb` models or modular kits under `sim/assets/` must regenerate `sim/assets/bundles/heavy_ink_embedded_assets.js` via `python3 tools/blender_pipeline/pack_embedded_glb_bundle.py` and bump cache-busters consistently across `sim/world25d/heavy_ink_3d.js`, `index.html`, `sim/index.html`, and `sim/world25d/asset_studio.html`.

## 2. 2.5D Heavy-Ink 3D Asset & Rigging Pipeline
- **Organic Characters**: Never author humanoid character bodies via procedural BMesh primitives. Generate character meshes from clean A-pose sheets (`design/art_bible/assets/<actor>_apose.png`) via `node tools/tokenhub_pipeline/run_tokenhub_actors.mjs run` (`hy-3d-3.6` + `hy-3d-rigging`, requiring Godot 4 via `PATH`, `GODOT_BIN`, or `/Applications/Godot.app` for FBX rig conversion), and retarget CC0 Quaternius UAL motions (`tools/blender_pipeline/stage_ual_animations.py`) using `tools/blender_pipeline/build_rigged_actors.py`.
- **TokenHub Billing Guard**: `run_tokenhub_actors.mjs run` is strictly scoped to character generation; `run-props` submits paid cloud prop tasks and must never be invoked without explicit user approval.
- **Hand & Weapon Grip Invariants**: Retargeting between A-pose character meshes and T-pose motion libraries must preserve full 3-axis orthonormal wrist alignment (swing + signed axial roll with forearm twist sharing), palmar socket offsets (`RightHandSocket` / `LeftHandSocket`), and animated finger-curl deformation bones.
- **macOS Blender Execution**: Run `/Applications/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python ...` from the Antigravity coordinator shell, never inside `codex-worker`'s `sandbox-exec` (which aborts Metal `MTLDevice` initialization).

## 3. Verification & Visual Sign-Off
- Keep all automated tests zero-disk-mutation (`PYTHONDONTWRITEBYTECODE=1`, no `os.tmpdir()` writes) so `codex-review` can execute them inside its read-only sandbox:
  - `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/blender_pipeline -p test_retarget_math.py -v`
  - `node --test sim/world25d/*.test.mjs`
  - `npm run build`
- For any 3D actor, weapon grip, shader, or scene layout change, inspect `sim/world25d/asset_studio.html` in `28% 细节特写` (`closeup`) via the `browser` subagent and verify the captured PNGs directly with `read_file` before delivery.

## 4. Godot 4.6 B2 Vertical Slice & Asset Pipeline
- **Engine & Render Backend**: The playable 3D action RPG vertical slice lives in `godot/` and targets Godot 4.6.3 (Metal 4.0 Forward+ on macOS). Run `/Applications/Godot.app/Contents/MacOS/Godot` from the coordinator shell (never inside `codex-worker`'s `sandbox-exec` for GUI/Metal captures).
- **B2 Architectural & Asset Pipeline**:
  - Author bespoke architectural props (`C01`–`C11`) from 3-view turnaround sheets (`design/b2_platform_assets/turnarounds/`) and detail crops (`design/b2_platform_assets/crops/`) using Blender 5.2 scripts in `tools/b2_blender_builders/` (or approved TokenHub `hy-3d-3.6` tasks), then promote final `.glb` assets into `godot/assets/b2_props/active/`.
  - Keep `godot/.godot/`, auto-extracted `.glb` PNGs under `godot/assets/b2_props/active/`, A/B staging copies (`blender/`, `cloud/`), `design/b2_platform_assets/models_meta/raw_glbs/`, and regenerable `tools/b2_blender_builders/textures/` git-ignored; run `/Applications/Godot.app/Contents/MacOS/Godot --headless --path godot --import` after fresh checkout or asset updates.
  - Strip all presigned COS URLs (`q-signature=`, `X-Amz-Signature=`) from `design/b2_platform_assets/models_meta/*.json` before committing.
- **Audio, Capture & Verification Invariants**:
  - Compute WAV loop endpoints via `SfxSynth.compute_loop_end(wav)` (`roundi(wav.get_length() * float(wav.mix_rate))`) on a duplicated stream so Godot 4.6 QOA-compressed imports loop at the full track duration.
  - Write capture PNGs and JSON reports through `AtomicFileWriter.write_exclusive_bytes()` (post-close byte-length verification + OS-native exclusive hard-link publish) paired with directory lock files so captures never overwrite existing files.
  - Zero-disk-mutation Godot guard command:
    - `/Applications/Godot.app/Contents/MacOS/Godot --headless --path godot --script res://tests/test_combat_math.gd`
  - Visual verification command (inspect all 4 PNGs directly with `read_file` before delivery):
    - `/Applications/Godot.app/Contents/MacOS/Godot --path godot -- --verify-capture <fresh_output_dir>`

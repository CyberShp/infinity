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

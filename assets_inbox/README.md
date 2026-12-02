# Infinity 3D Heavy-Ink Asset Inbox (`assets_inbox/`)

`assets_inbox/` holds untracked raw 2D/3D source artifacts before headless Blender 5.2 compiles them into tracked runtime `.glb` bundles under `sim/assets/`.

## Directory Structure

- `tripo/`: Approved Tripo Studio MCP (`tripo_multiview_to_model` + `tripo_rig_model(mixamo)` + `tripo_export_model`) raw cloud-rigged characters (`player/rigged/player_rigged.glb`, `lujin/rigged/lujin_rigged.glb`).
- `tokenhub/`: Tencent TokenHub (`hy-3d-3.6` + `hy-3d-rigging`) raw sculpted meshes, cloud-rigged characters (`player/rigged/player_rigged.glb`, `inspector/rigged/inspector_rigged.glb`), and generated prop source meshes (`props/*.glb`). The actor build uses procedural props sized to the hand grips.
- `tokenhub/concepts/<actor>_apose.png`: Optional A-pose image override for `player` or `inspector`. If the override is missing, TokenHub reads `design/art_bible/assets/<actor>_apose.png`.
- `animations/`: CC0 1.0 Quaternius Universal Animation Library packs (`UAL1_Standard.glb`, `UAL2_Standard.glb`) verified against `tools/blender_pipeline/ual_clip_catalog.json`.
- `concepts/`, `props/`, `characters/`, `motions/`: Drop-in folders for custom external assets processed by `tools/blender_pipeline/ingest_inbox.py` (`sim/assets/kits/ingested/` and `sim/assets/models/ingested/`).

## Reproducible Build Pipeline (Clean Checkout)

Note: Compiled production `.glb` bundles (`sim/assets/models/*.glb`, `sim/assets/kits/*.glb`, and `sim/assets/bundles/heavy_ink_embedded_assets.js`) are tracked directly in the repository, so running the game requires zero extra downloads. To rebuild the character or scene `.glb`s from scratch:

```bash
# 1. Download & SHA-256-verify the CC0 Quaternius UAL1 + UAL2 humanoid motion packs
python3 tools/blender_pipeline/stage_ual_animations.py

# 2. Generate & cloud-rig characters via Tencent TokenHub (~/.config/hunyuan-tokenhub/credentials.json; requires Godot 4 via PATH, GODOT_BIN, or /Applications/Godot.app for FBX->GLB rig conversion)
node tools/tokenhub_pipeline/run_tokenhub_actors.mjs run

# 3a. TokenHub-only rebuild (player + inspector without Tripo staging)
/Applications/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/blender_pipeline/build_rigged_actors.py -- --actor player --actor inspector --source-override player=tokenhub

# 3b. Full dual-source build (Tripo player + lujin + TokenHub inspector -> Godot 2K PBR & 2.5D web GLBs)
/Applications/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/blender_pipeline/build_rigged_actors.py

# 4. Build Z-01B Modular Subway Kit (.glb + layout JSON)
/Applications/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/blender_pipeline/build_metro_kit.py

# 5. Repack offline file:// Base64 GLB bundle
python3 tools/blender_pipeline/pack_embedded_glb_bundle.py

# 6. Optional: Ingest custom raw assets dropped into assets_inbox/{props,characters}/ (pass --overwrite to replace existing ingested GLBs)
/Applications/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/blender_pipeline/ingest_inbox.py -- --scan-all
```

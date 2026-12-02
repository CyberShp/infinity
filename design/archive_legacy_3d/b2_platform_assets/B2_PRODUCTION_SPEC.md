# B2 零号岛式候车站台 · 生产规格与落地清单

本文档固化 Godot 4.6（Metal 4.0 Forward+）垂直切片中已定型的建筑布局、11 项专建 3D 资产、单拍 `[E]` 技能规格、战斗实录拟音库以及光照着色器标准。建筑坐标基准见 [B2_PLATFORM_BLUEPRINT.md](B2_PLATFORM_BLUEPRINT.md)。

## 1. 场景空间与建筑定型

- **岛式站台主体**：`36.00 m × 14.00 m`（`x ∈ [-18, +18]`，`z ∈ [-7, +7]`，`y = 0.00`），南北两侧设 `y = -1.15 m` 轨沟与 `y = -0.95 m` 轨顶，北线停靠 27 m 废弃编组列车（车头 `C06_metro_train_head.glb` + 2 节 `C06_metro_coach_blender.glb` 延伸没入西隧道）。
- **西侧 B1 上行通道（`WestB1Passage`）**：西端端墙 `x = -18.00` 切开 `z ∈ [-5.30, -2.30], y ∈ [0.0, 5.10]` 洞口，向西延伸 7.50 m 构建上层 B1 水磨石站厅（`y = 3.20 m`）、瓷砖侧壁、半降锈蚀卷帘门、暖色顶灯溢光以及悬吊发光 `安全出口 B1` 标牌；扶梯踏步从站台直连 B1 平台。
- **北侧地下拱顶与工业灯具**：`z ∈ [-10.85, -3.55], y ∈ [4.55, 6.10]` 设 10 道混凝土拱肋（西端首肋齐平端墙 `x = -17.82`）、镀锌暖通风管、消防红漆喷淋管、桥架线槽与 7 组工业笼式荧光灯槽（5 亮含 1 组镇流器频闪 + 2 组熄灭破损）。
- **地表与墙面 PBR 着色器**：
  - [station_floor_pbr.gdshader](../../godot/shaders/station_floor_pbr.gdshader)：阴暗冷灰水磨石砖格、边缘羽化湿润积水（`roughness 0.13–0.19`）与毛细浸润晕、立柱/候车椅/扶梯口接触污渍、嵌入式黄色盲道与站端警示斜纹、法线斜率钳位防噪点。
  - [station_wall_pbr.gdshader](../../godot/shaders/station_wall_pbr.gdshader)：支持清水混凝土模板缝、北隧道壁面、上釉瓷砖与暗氧化钢四种材质模式。
- **南侧光场连续性**：南侧轨沟采用 5 组大张角重叠掠射灯（`x = -14, -7, 0, +7, +14`，`spot_angle = 68°`）拉出贯通全屏的冷银双轨金属高光；配合 3 组低能宽角悬挑补光托出南侧黄色警戒线与湿润台沿。

## 2. 11 项 B2 专建 3D 资产清单（`godot/assets/b2_props/active/`）

所有组件均按「三视图设计定稿（[turnarounds/](turnarounds/)）→ 细节切图（[crops/](crops/)）→ Blender 5.2 高精建模或云端 3D 生产 → Godot 4.6 Metal 4.0 实机对比定标」流程入库。

| 编号 | 激活资产文件 | 生产管线 | 关键特征与用途 |
| --- | --- | --- | --- |
| C01 | `C01_screen_door.glb` | Blender 5.2（[build_C01_screen_door.py](../../tools/b2_blender_builders/build_C01_screen_door.py)） | `4.00 × 2.40 × 0.35 m`，真透明裂纹夹胶玻璃、门楣滑道与金属铭牌 |
| C02 | `C02_platform_column.glb` | Blender 5.2（[build_C02_platform_column.py](../../tools/b2_blender_builders/build_C02_platform_column.py)） | `1.40 × 4.20 × 1.40 m`，320 块倒角青灰瓷砖、暗氧化钢包角与 `零号站` 标识 |
| C03 | `C03_subway_track.glb` | Blender 5.2（[build_C03_subway_track.py](../../tools/b2_blender_builders/build_C03_subway_track.py)） | `3.60 × 0.45 × 6.00 m`，1.435 m 标准轨距、0.60 m 枕木距、外侧黄色接触轨 |
| C04 | `C04_iron_bench.glb` | Blender 5.2（[build_C04_iron_bench.py](../../tools/b2_blender_builders/build_C04_iron_bench.py)） | `2.40 × 0.92 × 0.72 m`，多孔铸铁候车椅与镂空椅脚 |
| C05 | `C05_overhead_sign.glb` | Blender 5.2（[build_C05_overhead_sign.py](../../tools/b2_blender_builders/build_C05_overhead_sign.py)） | `3.20 × 0.95 × 0.32 m`，发光中文到站灯牌 `B2 零号站台 · 末班停运` |
| C06 | `C06_metro_train_head.glb` + `C06_metro_coach_blender.glb` | TokenHub `hy-3d-3.6` 车头 + Blender 5.2 车厢（[build_C06_metro_train_head.py](../../tools/b2_blender_builders/build_C06_metro_train_head.py)） | 车头鼻朝 `-Z` 停靠北线，串联 2 节 7.5 m 车厢延伸进西隧道 |
| C07 | `C07_escalator_stairwell.glb` | Blender 5.2（[build_C07_escalator_stairwell.py](../../tools/b2_blender_builders/build_C07_escalator_stairwell.py)） | 23 级扶梯踏步、裂纹玻璃护栏、`B2 通往 B1 大厅 ↑` 导视牌 |
| C08 | `C08_tunnel_portal_arch.glb` | Blender 5.2（[build_C08_tunnel_portal_arch.py](../../tools/b2_blender_builders/build_C08_tunnel_portal_arch.py)） | 66 块盾构混凝土管片环、限速牌与壁挂检修灯 |
| C09 | `C09_damaged_ad_lightbox.glb` | Blender 5.2（[build_C09_damaged_ad_lightbox.py](../../tools/b2_blender_builders/build_C09_damaged_ad_lightbox.py)） | 左侧余亮频闪灯管、破损地铁线路图与裂纹外罩 |
| C10 | `C10_fire_hydrant_conduit.glb` | TokenHub `hy-3d-3.6` 归一化 | `1.37 × 2.25 × 0.48 m`，暗红氧化消火栓箱、阀门与压力表管线 |
| C11 | `C11_station_kiosk.glb` | Blender 5.2（[build_C11_station_kiosk.py](../../tools/b2_blender_builders/build_C11_station_kiosk.py)） | 玻璃值班亭、内部操作台/CRT/话筒与外挂广播喇叭 |

## 3. 技能分工与战斗视觉节拍

- **常规救援技 `[E]` 断锋剑印**（[sword_array_vfx.gd](../../godot/scripts/vfx/sword_array_vfx.gd)）：
  - 全程 1.15 s 单拍结构：起手青光（`0.00–0.10 s`）→ 3 柄青钢灵剑以 25 ms 错拍垂直贯地（`0.16–0.21 s`）→ 紧凑地裂闪光与处决打断碎屑 → 抬升消散（`0.82–1.15 s`）。
  - 玩法救援与处决打断在按键帧即时生效；命中火花、伤害数字（[boss_inspector_ai.gd](../../godot/scripts/actors/boss_inspector_ai.gd)）、顿帧与镜头冲击统一同步在 `IMPACT_TIME = 0.18 s` 落剑拍，带 `_seal_vfx_token` 防止重开串帧。
- **远期终结技概念储备**（[design/vfx_concepts/](../vfx_concepts/)）：
  - 大规模剑阵与多阶段分镜概念素材保留在 `design/vfx_concepts/`（含动态分镜动图与说明），相关着色器（`sword_array_bagua.gdshader`、`guardian_dome.gdshader`）留作后续终结技扩展。

## 4. 战斗实录拟音库与音频总线

- **音频资产**：`godot/assets/audio/` 下共 15 条 44.1 kHz 16-bit 立体声 WAV，包含三段挥刃（`slash_0/1/2.wav`）、轻/重/暴击命中（`hit/heavy/crit.wav`）、精准弹反与格挡（`parry_perfect/guard.wav`）、闪避/预警/处决（`dodge/ping/execution.wav`）、落剑剑印（`sword_seal.wav`）、破防与受击（`break/hurt.wav`）及 8 秒无缝地下暖通环境底噪（`subway_ambience.wav`）。
- **混音与循环契约**（[sfx_synth.gd](../../godot/scripts/combat/sfx_synth.gd)）：
  - 10 路轮询复音池路由至独立 `SubwaySfx` 总线，挂载 `AudioEffectReverb`（`room_size = 0.42`，`wet = 0.14`）并附带 ±2%–5% 音高微扰。
  - 环境底噪循环点统一以 `compute_loop_end(wav) = roundi(wav.get_length() * float(wav.mix_rate))` 计算并复制流实例，兼容 Godot 4.6 QOA 压缩导入。

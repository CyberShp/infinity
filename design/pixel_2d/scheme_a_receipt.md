# B2 零号站台 · 方案 A 交付清单

单屏检票战以 720×450 渲染，整数放大到 1440×900。三张环境审图从已发布的 PNG 和清单合成。脚印、排序深度、角色方向、握柄位置和水面裁切均使用游戏中的坐标。动态点光与波纹随时间的表现由协调员在 Metal 4.0 上验收。

[场景全图](b2_stage_art_review.png) · [地格、脚印与近角](b2_grid_footprint_check.png) · [道具整数倍放大](b2_props_pixel_zoom.png) · [四向握持](b2_weapon_grip_review.png) · [概念图](b2_style_target.png)

## 检票战的地格与米尺

林彻向右待机首帧的头顶在 y=29，鞋底在 y=102。以 73 px 对应设定身高 1.76 m，竖直方向为 41.48 px/m。陆烬与检票员保留已验收的原生战斗姿态。每平方米用一块 64×32 的菱形表示，地轴分别沿 (+32,+16)、(−32,+16) 延伸。小件的边长取到最近的 1/16 格，每级台阶恰好横二、升降一。光从左上来，顶面、左面、右面的明度依次递减。

制作时先在同一块网格上放入未贴纹理的柱、横梁、座椅、行李和灭火器，再与三人、列车门及技能包的标准箱对照。最终贴面使用原画的水泥、锈钢、皮革和旧告示。左柱暖光出自带防护栅的壁灯。可走范围、两侧警示带与四块反射水面使用同一组站缘。

| 道具 | 占地 U × V（米） | 高度 | 图内近角（px） | 站台近角（px） |
|---|---|---|---|---|
| 左柱 / 壁灯 | 1 × 1 | 3.70 m / 153 px | (35,188) | (256,288) |
| 右柱 | 1 × 1 | 3.70 m / 153 px | (35,188) | (448,192) |
| 三座长椅 | 0.65 × 2 | 靠背 0.85 m / 35 px，座面 0.45 m / 19 px | (23,80) | (328,260) |
| 两层行李 | 0.42 × 0.70 | 下箱 0.30 m，叠高 0.55 m / 23 px | (17,44) | (392,224) |
| 贴柱灭火器 | 0.20 × 0.20 | 0.58 m / 24 px | (9,33) | (286,279) |
| 横梁及站牌 | 0.1875 × 6 | 上缘 3.48 m / 144 px，净空 2.50 m | (9,246) | (278,283) |

角色脚点碰撞使用地面的菱形，弹道检测使用道具的投影轮廓。螺接在柱面的站牌及柱面灭火器采用独立排序深度，前景遮挡与实际落点可分别核验。掩体回归分别验证枪口跨过遮挡物的近射、已经飞出的弹丸和无障碍走道里的正常射击。

## ImageGen 原图与提示词要点

| 源图 | 美术要求 |
|---|---|
| [林彻主图](sources/linche_melee.png) | 黑色层次短发、象牙围巾、分叉深色长衣。正背两个三分之四视角，单手握拳。 |
| [林彻持枪](sources/linche_carbine.png) | 以主图锁定面孔与衣装。短卡宾抵肩，一手握柄、一手托前护木，保留青色散热槽。 |
| [卡宾纵向视角](sources/linche_carbine_depth.png) | 以双手持枪图为参考，分别绘制朝向镜头、背向镜头的缩短透视。 |
| [宵练古铜法剑](sources/linche_jade.png) | 以主图和概念图为参考，绘制在手的细长青玉直刃、古铜小护手和前下方剑尖。 |
| [陆烬](sources/lujin.png) | 短黑发、橙边夹克，缠带手掌握住紧凑的琥珀热刃，正背三分之四视角。 |
| [检票员](sources/inspector.png) | 高大无面检票员，深色风衣和大檐帽。右手垂提红灯，左手握向地面的锈钢巨剪。 |
| [站台](sources/station_plate.png) | 8:5 斜俯视，远处拱顶、锈绿列车暖窗、双侧轨道、黄线和湿灰绿地砖，留出中央通道。 |
| [独立前景](sources/station_objects.png) | 原始材质图集。重绘后的构件从中取样混凝土、铁锈、皮革和旧告示。 |
| [HUD 三人头像](sources/portraits.png) | 三个等大方格。林彻和陆烬略向右，检票员略向左。保留白围巾、橙领、帽檐阴影，绘制清晰发束和有限色阶。 |

## 工程文件

| 目录 | 文件 |
|---|---|
| `godot/` | `project.godot` |
| `godot/scenes/` | `main_pixel_2d.tscn`、`station_journey.tscn` |
| `godot/scripts/pixel_2d/` | `pixel_main.gd`、`pixel_actor_rig.gd`、`pixel_player.gd`、`pixel_ally_lujin.gd`、`pixel_boss_inspector.gd`、`pixel_station_arena.gd`、`pixel_vfx.gd`、`pixel_hud.gd` |
| `tools/pixel_pipeline/` | `actor_art.py`、`compact_grid.py`、`compact_props.py`、`compact_platform.py`、`station_art.py`、`build_b2_pixel_assets.py`、`review_compact_station.py`、`test_pixel_pipeline.py` |
| `godot/tests/` | `test_pixel_2d.gd` |
| `godot/assets/pixel_2d/` | [manifest.json](../../godot/assets/pixel_2d/manifest.json) 和下列贴图，每张配有同名 `.png.import` 文件 |

完整站台从 `station_journey.tscn` 启动，采用 32×16 像素地格和 480×300 原生画面。本文的四镜头检票战可以通过 `main_pixel_2d.tscn` 单独启动。

要加入同姿势的新装备，在清单中登记目录 ID、姿势、武器格、握柄坐标、显示名和战斗类型。双手武器还需要各视角的支撑点和枪口。用 `equip_catalog_weapon(catalog_id, slot)` 装入快捷槽，人物、前手、枪口和 HUD 会随之切换。

## 复现与验收

在仓库根目录执行以下命令。前两条分别发布场景贴图与审图，四个测试命令可单独运行。

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tools/pixel_pipeline/build_b2_pixel_assets.py --station-only
PYTHONDONTWRITEBYTECODE=1 python3 tools/pixel_pipeline/review_compact_station.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/pixel_pipeline -p test_pixel_pipeline.py -v
/Applications/Godot.app/Contents/MacOS/Godot --headless --path godot --script res://tests/test_pixel_2d.gd
/Applications/Godot.app/Contents/MacOS/Godot --headless --path godot --script res://tests/test_combat_math.gd
/Applications/Godot.app/Contents/MacOS/Godot --headless --fixed-fps 60 --path godot --script res://tests/test_station_journey.gd
```

本次四组测试均以退出码 0 完成。像素管线 11 项、检票战 346 项、战斗数学 512 项全部通过，长旅程走通四区、双桥及东出口。核对了 55 张受保护 PNG 的 SHA-256 与修改时间。

协调员可在本机启用 Metal 并指定新的输出目录，显式选择紧凑检票战，产出总览、交锋、救援和握持特写四张 PNG。

```sh
/Applications/Godot.app/Contents/MacOS/Godot --path godot res://scenes/main_pixel_2d.tscn -- --verify-capture "$(mktemp -d /tmp/infinity-b2-metal-XXXXXX)"
```

## 52 张生产贴图

以下文件均位于 `godot/assets/pixel_2d/`。

| 原色 | 法线 | 发光 |
|---|---|---|
| [inspector_sheet.png](../../godot/assets/pixel_2d/inspector_sheet.png) | [inspector_sheet_n.png](../../godot/assets/pixel_2d/inspector_sheet_n.png) | [inspector_sheet_e.png](../../godot/assets/pixel_2d/inspector_sheet_e.png) |
| [linche_carbine_hand_front.png](../../godot/assets/pixel_2d/linche_carbine_hand_front.png) | [linche_carbine_hand_front_n.png](../../godot/assets/pixel_2d/linche_carbine_hand_front_n.png) | [linche_carbine_hand_front_e.png](../../godot/assets/pixel_2d/linche_carbine_hand_front_e.png) |
| [linche_carbine_sheet.png](../../godot/assets/pixel_2d/linche_carbine_sheet.png) | [linche_carbine_sheet_n.png](../../godot/assets/pixel_2d/linche_carbine_sheet_n.png) | [linche_carbine_sheet_e.png](../../godot/assets/pixel_2d/linche_carbine_sheet_e.png) |
| [linche_hand_front.png](../../godot/assets/pixel_2d/linche_hand_front.png) | [linche_hand_front_n.png](../../godot/assets/pixel_2d/linche_hand_front_n.png) | [linche_hand_front_e.png](../../godot/assets/pixel_2d/linche_hand_front_e.png) |
| [linche_sheet.png](../../godot/assets/pixel_2d/linche_sheet.png) | [linche_sheet_n.png](../../godot/assets/pixel_2d/linche_sheet_n.png) | [linche_sheet_e.png](../../godot/assets/pixel_2d/linche_sheet_e.png) |
| [lujin_sheet.png](../../godot/assets/pixel_2d/lujin_sheet.png) | [lujin_sheet_n.png](../../godot/assets/pixel_2d/lujin_sheet_n.png) | [lujin_sheet_e.png](../../godot/assets/pixel_2d/lujin_sheet_e.png) |
| [portraits_pixel.png](../../godot/assets/pixel_2d/portraits_pixel.png) | [portraits_pixel_n.png](../../godot/assets/pixel_2d/portraits_pixel_n.png) | [portraits_pixel_e.png](../../godot/assets/pixel_2d/portraits_pixel_e.png) |
| [props/bench.png](../../godot/assets/pixel_2d/props/bench.png) | [props/bench_n.png](../../godot/assets/pixel_2d/props/bench_n.png) | — |
| [props/fire_extinguisher.png](../../godot/assets/pixel_2d/props/fire_extinguisher.png) | [props/fire_extinguisher_n.png](../../godot/assets/pixel_2d/props/fire_extinguisher_n.png) | — |
| [props/gantry_sign.png](../../godot/assets/pixel_2d/props/gantry_sign.png) | [props/gantry_sign_n.png](../../godot/assets/pixel_2d/props/gantry_sign_n.png) | [props/gantry_sign_e.png](../../godot/assets/pixel_2d/props/gantry_sign_e.png) |
| [props/luggage.png](../../godot/assets/pixel_2d/props/luggage.png) | [props/luggage_n.png](../../godot/assets/pixel_2d/props/luggage_n.png) | — |
| [props/pillar_left.png](../../godot/assets/pixel_2d/props/pillar_left.png) | [props/pillar_left_n.png](../../godot/assets/pixel_2d/props/pillar_left_n.png) | [props/pillar_left_e.png](../../godot/assets/pixel_2d/props/pillar_left_e.png) |
| [props/pillar_right.png](../../godot/assets/pixel_2d/props/pillar_right.png) | [props/pillar_right_n.png](../../godot/assets/pixel_2d/props/pillar_right_n.png) | — |
| [props/puddle_0.png](../../godot/assets/pixel_2d/props/puddle_0.png) | [props/puddle_0_n.png](../../godot/assets/pixel_2d/props/puddle_0_n.png) | — |
| [props/puddle_1.png](../../godot/assets/pixel_2d/props/puddle_1.png) | [props/puddle_1_n.png](../../godot/assets/pixel_2d/props/puddle_1_n.png) | — |
| [props/puddle_2.png](../../godot/assets/pixel_2d/props/puddle_2.png) | [props/puddle_2_n.png](../../godot/assets/pixel_2d/props/puddle_2_n.png) | — |
| [props/puddle_3.png](../../godot/assets/pixel_2d/props/puddle_3.png) | [props/puddle_3_n.png](../../godot/assets/pixel_2d/props/puddle_3_n.png) | — |
| [station_plate.png](../../godot/assets/pixel_2d/station_plate.png) | [station_plate_n.png](../../godot/assets/pixel_2d/station_plate_n.png) | [station_plate_e.png](../../godot/assets/pixel_2d/station_plate_e.png) |
| [vfx_pixel.png](../../godot/assets/pixel_2d/vfx_pixel.png) | [vfx_pixel_n.png](../../godot/assets/pixel_2d/vfx_pixel_n.png) | [vfx_pixel_e.png](../../godot/assets/pixel_2d/vfx_pixel_e.png) |
| [weapons_pixel.png](../../godot/assets/pixel_2d/weapons_pixel.png) | [weapons_pixel_n.png](../../godot/assets/pixel_2d/weapons_pixel_n.png) | [weapons_pixel_e.png](../../godot/assets/pixel_2d/weapons_pixel_e.png) |

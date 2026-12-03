#!/usr/bin/env python3
"""Draw the Station Zero approval plan and register a route overlay to its key art."""

import argparse
import json
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'design/pixel_2d/world_map'
SPEC = OUT / 'station_zero_world_layout.json'
SIZE = (4384, 2480)
ORIGIN = (1744, 224)
FLOORS = {
    "A1": "#615b4a", "A2": "#675f4e", "A3": "#4c5657", "A4": "#47595c",
    "A5": "#504b45", "A6": "#34534f", "A7": "#345d5e", "A8": "#525959",
    "A9": "#45615e", "A10": "#455156",
}
ACCENTS = {
    "A1": "#e8cc99", "A2": "#f3ce89", "A3": "#e8cba6", "A4": "#9dbdc7",
    "A5": "#e5a079", "A6": "#8fcbaf", "A7": "#88dfda", "A8": "#f3c86e",
    "A9": "#88c6ad", "A10": "#9ac3cf",
}
(IVORY, PALE, DARK) = ('#eff0df', '#a7c2bd', '#101e25')
(AMBER, CYAN) = ('#f6c77f', '#97ece2')


def project(x, z, h=0):
    return (round(ORIGIN[0] + 16 * (x - z)), round(ORIGIN[1] + 8 * (x + z) - 20 * h))


def tint(color, factor=1, add=0):
    color = color.lstrip('#')
    channels = [max(0, min(255, round(int(color[i:i + 2], 16) * factor + add))) for i in (0, 2, 4)]
    return tuple(channels)


@lru_cache(maxsize=None)
def font(size, mono=False):
    files = (["/System/Library/Fonts/Menlo.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
             if mono else ["/System/Library/Fonts/Hiragino Sans GB.ttc",
                           "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                           "C:/Windows/Fonts/msyh.ttc"])
    for name in files:
        if Path(name).is_file():
            return ImageFont.truetype(name, size)
    raise FileNotFoundError('Install a Chinese sans face for the diagram, or supply it at a listed font path.')


def corners(rect, h):
    (x, z, X, Z) = rect
    return [project(x, z, h), project(X, z, h), project(X, Z, h), project(x, Z, h)]


def floor(draw, rect, h, color, stroke=None):
    draw.polygon(corners(rect, h), fill=color, outline=stroke)


def wire(draw, a, b, color, width=1):
    draw.line((project(*a), project(*b)), fill=color, width=width)


def solid(draw, rect, bottom, top, color, rim=None):
    if top <= bottom:
        floor(draw, rect, top, color, rim)
        return
    (foot, cap) = (corners(rect, bottom), corners(rect, top))
    draw.polygon([cap[1], cap[2], foot[2], foot[1]], fill=tint(color, 0.52), outline=tint(color, 0.36))
    draw.polygon([cap[2], cap[3], foot[3], foot[2]], fill=tint(color, 0.76), outline=tint(color, 0.42))
    draw.polygon(cap, fill=tint(color, 1.04), outline=rim or tint(color, 1.16))


def pane(draw, start, end, h1, h2, color):
    (a, b) = (start, end)
    draw.polygon([project(*a, h1), project(*b, h1), project(*b, h2), project(*a, h2)], fill=color)


def stripe_face(draw, rect, h, upper, along_x, color, pitch=1.0):
    (x, z, X, Z) = rect
    (lo, hi) = (x, X) if along_x else (z, Z)
    u = lo + 0.25
    while u < hi:
        a = (u, Z) if along_x else (X, u)
        wire(draw, (*a, h), (*a, upper), color)
        u += pitch


def room_floor(d, rect, h, key):
    base = FLOORS[key]
    (x, z, X, Z) = rect
    solid(d, rect, min(-3.3, h - 0.8), h, base)
    for xx in range(math.ceil(x), math.ceil(X) + 1):
        c = tint(base, 0.8 if xx % 4 == 0 else 0.93)
        wire(d, (xx, z, h), (xx, Z, h), c)
    for zz in range(math.ceil(z), math.ceil(Z) + 1):
        c = tint(base, 0.78 if zz % 4 == 0 else 0.91)
        wire(d, (x, zz, h), (X, zz, h), c)
    for xx in range(math.ceil(x / 4) * 4, math.ceil(X), 4):
        for zz in range(math.ceil(z / 4) * 4, math.ceil(Z), 4):
            if x < xx < X and z < zz < Z:
                (px, py) = project(xx, zz, h)
                d.point((px, py), fill=tint(base, 1.34))


def rails(d, band):
    (x, z, X, Z) = band['rect']
    y = band['elevation_m']
    center = (x + X) / 2
    floor(d, band['rect'], y - 0.26, '#172429')
    for zz in range(math.ceil(z), math.ceil(Z)):
        floor(d, [center - 1.4, zz, center + 1.4, zz + 0.29], y - 0.16, '#516064')
    for xx in (center - 0.75, center + 0.75):
        solid(d, [xx - 0.09, z, xx + 0.09, Z], y - 0.1, y, '#acc4c2')
    for xx in [x, X]:
        wire(d, (xx, z, y), (xx, Z, y), '#a5a48d', 2)


def wall_segment(d, axis, fixed, lo, hi, height, base, glass, back):
    width = 0.42 if back else 0.3
    rect=[fixed-width/2,lo,fixed+width/2,hi] if axis=='x' else [lo,fixed-width/2,hi,fixed+width/2]
    if glass:
        solid(d, rect, base, base + 0.48, '#788c86')
        solid(d, rect, base + 0.49, height, '#6a9a96', '#b7e6d9')
        stripe_face(d, rect, base + 0.5, height, axis == 'z', '#bcdfd6', 2.5)
    else:
        solid(d, rect, base, height, '#63727a', '#bdc6b1' if back else '#81908a')
        (x, z, X, Z) = rect
        side = fixed + width / 2
        if height - base > 0.85:
            for y in (base + 0.28, height - 0.22):
                (a, b) = ((side, lo, y), (side, hi, y)) if axis == 'x' else ((lo, side, y), (hi, side, y))
                wire(d, a, b, '#85989a')
            for u in range(4 * math.ceil(lo / 4), math.ceil(hi), 4):
                a = (side, u) if axis == 'x' else (u, side)
                wire(d, (*a, base + 0.3), (*a, height - 0.25), '#4c625f')


def rect_text(d, world, word, size):
    d.text(project(*world), word, font=font(size, True), fill=IVORY, anchor='mm', stroke_width=2, stroke_fill=DARK)


def equipment(d, mark):
    r = mark['rect']
    (x, z, X, Z) = r
    h = mark['elevation_m']
    H = h + mark['height_m']
    k = mark['kind'].lower()
    key = (k + ' ' + mark['id']).lower()
    (cx, cz) = ((x + X) / 2, (z + Z) / 2)
    if k in ('kiosk', 'shutter_shop'):
        solid(d, r, h, H, '#677971')
        along_x = X - x > Z - z
        (a, b) = ((x + 0.18, Z), (X - 0.18, Z)) if along_x else ((X, z + 0.18), (X, Z - 0.18))
        pane(d, a, b, h + 0.14, H - 0.49, '#465856')
        for i in range(max(0, round((H - h - 0.7) / 0.17))):
            wire(d, (*a, h + 0.18 + i * 0.17), (*b, h + 0.18 + i * 0.17), '#899285')
        pane(d, a, b, H - 0.43, H - 0.18, '#c6ac79')
        solid(d, [x - 0.14, z - 0.14, X + 0.14, Z + 0.14], H - 0.09, H, '#8d9182')
        return
    if k == 'console':
        solid(d, r, h, h + 0.67, '#7a8f84')
        count = max(2, round((X - x) / 1.5))
        for i in range(count):
            a = x + 0.2 + (X - x - 0.4) * i / count
            b = x + (X - x - 0.4) * (i + 1) / count
            solid(d, [a, z + 0.2, b, z + 1.05], h + 0.67, H, '#546e66')
            pane(d, (a + 0.08, z + 1.05), (b - 0.08, z + 1.05), h + 0.78, H - 0.12, '#8bcfbc')
            floor(d, [a, z + 1.16, b, z + 1.55], h + 0.68, '#4b625d')
        return
    if k == 'map_table':
        solid(d, r, h, H, '#73877e')
        floor(d, [x + 0.2, z + 0.2, X - 0.2, Z - 0.2], H + 0.01, '#b5c7a9')
        for i in range(1, 4):
            wire(d, (x + i, z + 0.3, H + 0.02), (x + i + 0.2, Z - 0.27, H + 0.02), '#567e72')
        return
    if k == 'floor_inlay':
        for (dx, dz) in [(0, -1), (1, 0), (0, 1), (-1, 0)]:
            mid = (cx + dx * 1.35, cz + dz * 1.35, h + 0.02)
            wire(d, (cx + 0.35 * dx, cz + 0.35 * dz, h + 0.02), mid, '#d8c186', 3)
            for side in [-1, 1]:
                wire(d,mid,(mid[0]-.4*dx+side*.27*dz,mid[1]-.4*dz+side*.27*dx,mid[2]),"#d8c186",2)
        return
    if k == 'pump':
        solid(d, r, h, h + 0.25, '#517269')
        for i in range(3):
            px = x + (X - x) * (i + 0.5) / 3
            solid(d, [px - 0.5, z + 0.52, px + 0.5, Z - 0.5], h + 0.25, H - 0.32, '#697d70')
            (sx, sy) = project(px, Z - 0.4, H - 0.5)
            d.ellipse((sx - 8, sy - 8, sx + 8, sy + 8), outline='#c09775', width=3)
            d.line((sx - 6, sy, sx + 6, sy), fill='#bd987a', width=2)
            d.line((sx, sy - 6, sx, sy + 6), fill='#bd987a', width=2)
        return
    if k == 'extinguisher':
        solid(d, r, h, H, '#bd6d51')
        return
    if k == 'signal':
        solid(d, [cx - 0.09, cz - 0.09, cx + 0.09, cz + 0.09], h, H, '#83928d')
        (sx, sy) = project(cx, cz, H)
        d.rectangle((sx - 4, sy - 8, sx + 4, sy + 6), fill='#304345', outline='#a8a58a')
        d.ellipse((sx - 2, sy - 5, sx + 2, sy - 1), fill='#db9375')
        return
    if k in ('s4_booth', 'm04_exit'):
        solid(d, r, h, H, '#6b8074')
        pane(d, (x + 0.25, Z), (X - 0.25, Z), h + 0.15, H - 0.55, '#344f50')
        label = 'M04' if k == 'm04_exit' else 'S4'
        wire(d, (x + 0.1, Z, H - 0.15), (X - 0.1, Z, H - 0.15), CYAN if label == 'M04' else AMBER, 4)
        rect_text(d, (cx, Z, H - 0.56), label, 15)
        return
    if 'transformer' in k:
        solid(d, r, h, h + 0.28, '#696b61')
        solid(d, [x + 0.1, z + 0.1, X - 0.1, Z - 0.1], h + 0.28, H - 0.35, '#a08568')
        for n in range(1, 8):
            y = h + 0.3 + (H - h - 0.8) * n / 8
            solid(d, r, y, y + 0.07, '#826e5c', '#c3a480')
        for u in (0.27, 0.7):
            a = x + (X - x) * u
            solid(d, [a - 0.09, cz - 0.2, a + 0.12, cz + 0.2], H - 0.35, H, '#a2bcb9')
        return
    if 'gantry' in key:
        high = H - 0.95
        for (xx, zz) in ((x + 0.4, z + 0.4), (X - 0.4, Z - 0.4)):
            solid(d, [xx - 0.3, zz - 0.3, xx + 0.3, zz + 0.3], h, H, '#809089')
        solid(d, r, high, H, '#897956', '#d0c196')
        rect_text(d, (cx, cz, H - 0.45), 'B2', 20)
        return
    if 'clock' in key:
        solid(d, r, h, h + 0.25, '#6f7f79')
        solid(d, [cx - 0.2, cz - 0.2, cx + 0.2, cz + 0.2], h + 0.25, H - 0.55, '#989983')
        (px, py) = project(cx, cz, H - 0.45)
        rad = 12
        d.ellipse((px - rad, py - rad, px + rad, py + rad), fill='#183335', outline='#dfc98e', width=2)
        d.line((px, py, px, py - rad + 3), fill=IVORY, width=2)
        text='00:00' if mark['zone']=='A2' else '23:59'
        d.text((px,py+rad+2),text,font=font(15,True),fill=AMBER,anchor='mt',stroke_width=2,stroke_fill=DARK)
        return
    if any(t in key for t in ('rail_trench','drain','sump','sluice','grate','hatch','busbar','duct','pipe')):
        floor(d, r, h + 0.025, '#284344', '#8ea49a')
        long_x = X - x > Z - z
        (lo, hi) = (x, X) if long_x else (z, Z)
        for u in range(math.ceil(lo * 2), math.floor(hi * 2) + 1):
            a = u / 2
            if long_x:
                wire(d, (a, z, h + 0.04), (a, Z, h + 0.04), '#658278')
            else: wire(d,(x,a,h+.04),(X,a,h+.04),"#658278")
        if 'pipe' in key:
            for s in (0.22, 0.5, 0.78):
                a,b=((x,z+(Z-z)*s,H),(X,z+(Z-z)*s,H)) if long_x else ((x+(X-x)*s,z,H),(x+(X-x)*s,Z,H))
                wire(d, a, b, '#8d7965', 5)
                wire(d, a, b, '#b8ab87', 1)
        return
    if k == 'bench':
        solid(d, r, h, h + 0.24, '#596965')
        solid(d, r, h + 0.36, h + 0.48, '#9e8875')
        along_x = X - x > Z - z
        rr = [x, z, X, z + 0.22] if along_x else [x, z, x + 0.22, Z]
        solid(d, rr, h + 0.45, H, '#8d9581')
        return
    if any((t in key for t in ('colonnade', 'column', 'pillar'))):
        solid(d, r, h, h + 0.2, '#697f7d')
        xx = min((X - x) / 5, 0.24)
        zz = min((Z - z) / 5, 0.24)
        solid(d, [x + xx, z + zz, X - xx, Z - zz], h + 0.2, H - 0.15, '#718780')
        solid(d, r, H - 0.15, H, '#a9b7a1')
        return
    if any((t in key for t in ('console', 'server', 'rack', 'switchgear', 'cabinet', 'archive', 'capacitor'))):
        solid(d, r, h, H, '#718982' if mark['zone'] == 'A7' else '#7a7770')
        long_x = X - x > Z - z
        stripe_face(d, r, h + 0.08, H - 0.12, long_x, '#344e4c', 0.62)
        for i in range(max(2, round(max(X - x, Z - z)))):
            t = (i + 0.38) / max(2, round(max(X - x, Z - z)))
            q = (x + (X - x) * t, Z, H - 0.36) if long_x else (X, z + (Z - z) * t, H - 0.36)
            (px, py) = project(*q)
            d.rectangle((px - 2, py - 1, px + 2, py + 1), fill=CYAN if i % 3 else AMBER)
        return
    if any(t in key for t in ('kiosk','shop','booth','shutter','m04','gate','scanner','relay','s4','office')):
        solid(d, r, h, H, '#727d74', '#bdc1a6')
        stripe_face(d, r, h + 0.18, H - 0.28, X - x > Z - z, '#4d605b', 0.55)
        if X - x > Z - z:
            pane(d, (x + 0.18, Z), (X - 0.18, Z), H - 0.37, H - 0.17, AMBER)
        else:
            pane(d, (X, z + 0.18), (X, Z - 0.18), H - 0.37, H - 0.17, AMBER)
        return
    if 'spawn' in key or 'boss' in key or 'exit_point' in key:
        return
    solid(d, r, h, H, '#82958a')
    if X - x >= 3 or Z - z >= 3:
        stripe_face(d, r, h + 0.05, H - 0.08, X - x > Z - z, '#526a64', 0.8)



ZONE_SHORT = {
    'A1': '站外安检厅', 'A2': '付费中庭', 'A3': '商业换乘廊', 'A4': '站务办公区',
    'A5': '高压变电室', 'A6': '排水管廊', 'A7': '信号总控室',
    'A8': '零号主站台', 'A9': '幽灵列车', 'A10': '东检修侧台',
}
ZONE_CARDS = {
    'A1': (29, 8, 3.2), 'A2': (19, 46, 3.2), 'A3': (83, 53, 0),
    'A4': (70, 11, 0), 'A5': (27, 98, 0), 'A6': (78, 98, -2.8),
    'A7': (95, 19, 1.2), 'A8': (116, 61, 0), 'A9': (136, 48, 0),
    'A10': (152, 51, 0),
}
DOOR_OFFSETS = {
    'S1': (37,-55), 'S2': (37,38), 'S3': (35,-45), 'S4': (-40,-44),
    'S5': (-46,42), 'S6': (-46,46), 'S7': (38,-42), 'S8': (48,34),
    'S9': (40,-40), 'S10': (-43,-45), 'S11': (51,-45), 'S12': (-47,43),
}


def rail_fence(d, start, end, base, height, glass):
    x,z = start
    X,Z = end
    count = max(1, math.ceil(math.dist(start,end) / 2.4))
    for i in range(count):
        a, b = i/count,(i+1)/count
        left = (x+(X-x)*a,z+(Z-z)*a)
        right = (x+(X-x)*b,z+(Z-z)*b)
        if glass:
            pane(d,left,right,base+.12,base+height-.08,'#6a9291')
        else:
            wire(d,(*left,base+height*.45),(*right,base+height*.45),'#839390',2)
        wire(d,(*left,base+.04),(*left,base+height),'#b3c3b8',3)
    wire(d,(*end,base+.04),(*end,base+height),'#b3c3b8',3)
    wire(d,(*start,base+height),(*end,base+height),'#e1d7ba',3)


def draw_wall(d, wall):
    a,b = wall['a'],wall['b']
    bottom, height = wall['base_m'],wall['height_m']
    kind = wall['kind']
    if kind=='sealed_shutter':
        pane(d,a,b,bottom,bottom+height,'#5d6d71')
        for i in range(1,math.ceil(height*4)):
            wire(d,(*a,bottom+i*.24),(*b,bottom+i*.24),'#869693',2)
        wire(d,(*a,bottom+height),(*b,bottom+height),'#cec298',4)
        return
    if kind in ('queue_rail','queue_fence','steel_railing','serpentine_rail','stainless_rail'):
        rail_fence(d,a,b,bottom,height,False)
        return
    if 'glass' in kind:
        rail_fence(d,a,b,bottom,height,True)
        return
    axis = 'x' if a[0]==b[0] else 'z'
    k = 1 if axis=='x' else 0
    lo, hi = sorted((a[k],b[k]))
    cap = min(height,2.55)
    if kind in ('concrete','sealed_shutter') and (a[0] == b[0] == 0 or a[1] == b[1] == 0):
        cap = min(height,3.7)
    wall_segment(d,axis,a[1-k],lo,hi,bottom+cap,bottom,False,True)


def stair(d, start, end, width, escalator=False):
    x,z,h = start
    X,Z,H = end
    length = math.hypot(X-x,Z-z)
    if length<.1:
        return
    dx,dz = (X-x)/length,(Z-z)/length
    def side(t, offset,up=0):
        return (x+(X-x)*t-dz*offset,z+(Z-z)*t+dx*offset,h+(H-h)*t+up)
    d.polygon([project(*side(t,s)) for t,s in [(0,-width/2),(1,-width/2),(1,width/2),(0,width/2)]],
              fill='#626d68',outline='#c5b894')
    for i in range(math.ceil(length/.46)+1):
        t = i/math.ceil(length/.46)
        wire(d,side(t,-width/2),side(t,width/2),'#bdbea7' if i%2==0 else '#8c9c90',2)
    for offset in ([-width/2,-width/6,width/6,width/2] if escalator else [-width/2,width/2]):
        pts = [project(*side(0,offset)),project(*side(1,offset)),
               project(*side(1,offset,.78)),project(*side(0,offset,.78))]
        d.polygon(pts, fill='#73817a',outline='#a5b2a4')
        wire(d,side(0,offset,.8),side(1,offset,.8),'#e9c57e',3)


def sunken_stair(d,a,b,width):
    # The retaining well surrounds only the open run. The covered section
    # under the ballast stays concealed in the main architectural view.
    x,z,h=a
    X,Z,H=b
    length=math.hypot(X-x,Z-z)
    if not length:
        return
    ox,oz = -(Z-z)*width/(2*length),(X-x)*width/(2*length)
    rim=max(h,H)
    mouth=[project(*pt,rim) for pt in ((x+ox,z+oz),(X+ox,Z+oz),(X-ox,Z-oz),(x-ox,z-oz))]
    d.polygon(mouth,fill='#14272c',outline='#dbbc80')
    stair_layer=Image.new('RGBA',d._image.size)
    stairs=ImageDraw.Draw(stair_layer)
    for s in (-1,1):
        stairs.polygon([project(x+ox*s,z+oz*s,rim+.08),project(X+ox*s,Z+oz*s,rim+.08),
                        project(X+ox*s,Z+oz*s,H),project(x+ox*s,z+oz*s,h)],fill='#2c3839')
    stair(stairs,a,b,width)
    clip=Image.new('L',d._image.size,0)
    ImageDraw.Draw(clip).polygon(mouth, fill=255)
    alpha=ImageChops.multiply(clip,stair_layer.getchannel('A'))
    d._image.paste(stair_layer,(0,0),alpha)
    for s in (-1,1):
        wire(d,(x+ox*s,z+oz*s,rim+.08),(X+ox*s,Z+oz*s,rim+.08),'#e3bd76',3)


def draw_portal(d, gate):
    key = gate['id']
    x,z,h = gate['anchor']
    path = gate['path']
    if key in ('S11','S12'):
        for a,b in zip(path,path[1:]):
            if abs(a[2]-b[2])>.15 and (key=='S11' and max(a[0],b[0])<=130 or min(a[0],b[0])>=146):
                sunken_stair(d,a,b,3.2)
        if key=='S12':
            pane(d,(107.8,86.5),(107.8,91.5),-2.8,-.5,'#1b3236')
            wire(d,(107.8,86.5,-.48),(107.8,91.5,-.48),'#aab69e',4)
        return
    if key=='S3':
        for a,b in zip(path,path[1:]):
            if abs(a[2]-b[2])>.03:
                stair(d,a,b,9.0,True)
        return
    if key=='S8':
        return
    if key=='S10':
        for zz in (44.4,55.6):
            solid(d,[107.6,zz-.35,108.4,zz+.35],0,4,'#87a096')
        solid(d,[107.6,44,108.4,56],3.7,4.18,'#82958a')
        return
    if key=='S1':
        return  # Rendered as twelve individual lanes, a booth and the locked side gate.
    widths={'S2':3,'S4':4,'S5':4,'S6':5,'S7':4,'S9':4}
    if key not in widths:
        return
    if key in ('S6','S9'):
        for a,b in zip(path,path[1:]):
            if abs(a[2]-b[2])>.03:
                stair(d,a,b,2.6)
    if key=='S7':
        # The short rise belongs inside the locked staff vestibule, behind
        # the red reader. The glass curtain wall towards A3 stays continuous.
        for a,b in zip(path,path[1:]):
            if a[2]!=b[2]:
                stair(d,a,b,2.4)
        for zz in (14.3,17.7):
            rail_fence(d,(80.3,zz),(83.3,zz),.9,1.55,True)
        solid(d,[83.15,14.3,83.45,17.7],1.2,3.2,'#778b82')
    width=widths[key]
    axis='x' if key in ('S5','S6','S7') else 'z'
    rect=[x-.24,z-width/2,x+.24,z+width/2] if axis=='x' else [x-width/2,z-.24,x+width/2,z+.24]
    bottom=3.2 if key=='S2' else 0
    solid(d,rect,bottom,bottom+2.2,'#886858' if key in ('S5','S6') else '#6e8180','#e2b77d')
    dx,dz = (.25,0) if axis=='x' else (0,.25)
    wire(d,(x+dx,z+dz,bottom+.15),(x+dx,z+dz,bottom+2.05),'#263d42',2)
    sx,sy = project(x+dx+.25,z+dz+.25,bottom+1.65)
    d.rectangle((sx-2,sy-3,sx+2,sy+2),fill='#f08c68')


def draw_car(d,rect,is_north,doors):
    x,z,X,Z=rect
    solid(d,[x+.18,z+.2,X-.18,Z-.2],-1.35,-.22,'#426162')
    solid(d,[x,z+.2,X,Z-.2],-.22,0,'#a59b7e')
    solid(d,[X-.22,z+.2,X,Z-.2],0,.68,'#588580')
    solid(d,[x,z+.2,X,z+.48],0,1.65,'#427a75')
    solid(d,[x,Z-.48,X,Z-.2],0,1.2,'#427a75')
    span=sorted((r[1],r[3]) for r in doors if z<=r[1]<Z)
    cursor=z+.48
    for left,right in span+[(Z-.48,Z-.48)]:
        if left>cursor:
            solid(d,[x,cursor,x+.22,left],0,1.46,'#4e837d')
        cursor=right
    for start in range(math.ceil(z+1.6),int(Z-2),3):
        if is_north and start<z+4:
            continue
        solid(d,[X-1.04,start,X-.28,start+1.5],.2,.61,'#c5ab87')
        if not any(lo-.5<start<hi+.5 for lo,hi in span):
            solid(d,[x+.32,start,x+1.02,start+1.5],.2,.61,'#c5ab87')
    if not is_north:
        wire(d,(x+1.18,z+1.4,1.85),(x+1.18,Z-1.4,1.85),'#b6aa88',2)
        for zz in range(math.ceil(z+2.5),int(Z-1.5),3):
            sx,sy=project(x+1.18,zz,1.52)
            d.ellipse((sx-3,sy-4,sx+3,sy+4),outline='#d3bc8c',width=1)
    if is_north:
        solid(d,[x+.65,z+.67,X-.7,z+2.06],.16,1.0,'#558986')
        floor(d,[x+1.25,z+.9,X-1.4,z+1.42],1.02,'#b4e4ce')
        solid(d,[x+.28,z+3.2,X-1.7,z+3.38],0,1.2,'#78928a')


def front_signal_portal(d,x,z):
    # Tunnel shell in section at the open end of the building.
    floor(d,[x-3.8,z-.18,x+3.8,z+.18],-1.8,'#172429')
    for side in (-1,1):
        xx=x+side*3.5
        solid(d,[xx-.25,z-.22,xx+.25,z+.22],-1.8,1.8,'#60706b')
    outline=[(-3.4,-1.8),(-3.4,1.45),(-2.35,2.65),(2.35,2.65),(3.4,1.45),(3.4,-1.8)]
    if z==0:
        d.polygon([project(x+dx,z,h) for dx,h in outline],fill='#13252a')
    else:
        # At the near cut, leave the inside of the arch open to view the rails.
        # Only the masonry arch appears above the line; its springline is at
        # the end of the railway, outside the movement envelope.
        for dx in (-.75,.75):
            wire(d,(x+dx,103.4,-1.8),(x+dx,104.55,-1.8),'#b8c3b8',2)
    for p,q in zip(outline,outline[1:]):
        wire(d,(x+p[0],z,p[1]),(x+q[0],z,q[1]),'#9da99e',7)
    sx,sy=project(x-3.05,z,1.14)
    d.rectangle((sx-5,sy-8,sx+5,sy+9),fill='#284149',outline='#bac1ac')
    d.ellipse((sx-2,sy-5,sx+2,sy-1),fill='#f88862')
    d.ellipse((sx-2,sy+2,sx+2,sy+6),fill='#efbf72')


def draw_fixture(d, obj):
    k=obj['kind']
    r=obj['rect']
    x,z,X,Z=r
    h=obj['elevation_m']
    H=h+obj['height_m']
    cx,cz=(x+X)/2,(z+Z)/2
    mapped={'switchboard':'switchgear','map_table':'map_table','signal_booth':'s4_booth',
            'hydraulic_door':'m04_exit','xray':'scanner','archive':'cabinet',
            'rolling_shutter':'shutter_shop','drain_wheel':'pump','shop':'shutter_shop',
            'cctv_console':'console','server_rack':'server','payphone':'kiosk'}
    if k=='booth' and obj.get('solid_rects'):
        for part in obj['solid_rects']:
            draw_fixture(d,{**obj,'rect':part,'solid_rects':[]})
        for xx in (x,X):
            wire(d,(xx,obj['solid_rects'][0][3],H),(xx,obj['solid_rects'][-1][1],H),'#b6afa0',3)
        return
    if k=='scanner':
        solid(d,[x+.13,z+.16,X-.13,Z-.16],h+.35,h+.77,'#68817e')
        for i in range(math.ceil((Z-z)*2.8)):
            zz=z+.14+i/2.8
            wire(d,(x+.21,zz,h+.79),(X-.21,zz,h+.79),'#a2b1a2',2)
        solid(d,[x,cz-.87,X,cz+.87],h+.72,H,'#839993')
        pane(d,(x+.26,cz+.88),(X-.26,cz+.88),h+.78,H-.16,'#263c42')
        return
    if k=='hydraulic_door':
        solid(d,[x,z,X,z+.4],h,H,'#74837c')
        solid(d,[X-.38,z,X,Z],h,H,'#677d78')
        for i in (0,1):
            zz=z+.28+i*(Z-z-.56)/2
            solid(d,[x,zz,x+.3,zz+(Z-z-.56)/2-.08],h,h+2.65,'#637876')
        for zz in (z+1.15,Z-1.15):
            solid(d,[x+.4,zz-.15,X-.6,zz+.15],h+1.35,h+1.56,'#a39471')
        px,py=project(x+.38,Z-1.3,h+1.26)
        d.ellipse((px-7,py-7,px+7,py+7),outline='#d6b478',width=3)
        rect_text(d,(x+.25,cz,h+2.06),'M04',17)
        return
    if k=='tactile_strip':
        return  # Rendered as alternating safety tiles over the platform slab.
    if k in ('turnstile_lane','turnstile'):
        # A single lane has a reader on either side and a closed pair of glazed wings.
        for x1 in (x,X-.16):
            solid(d,[x1,z,x1+.16,Z],h,h+.98,'#99a59a')
        solid(d,[x+.16,cz-.075,X-.16,cz+.075],h+.2,h+.82,'#83adab')
        sx,sy=project(x+.1,z+.3,h+1.0)
        d.rectangle((sx-2,sy-2,sx+2,sy+1),fill='#cdda8a')
        return
    if k in ('metal_detector','detector'):
        for xx in (x+.16,X-.16):
            solid(d,[xx-.12,cz-.29,xx+.12,cz+.29],h,H,'#859f9b')
        solid(d,[x,cz-.29,X,cz+.29],H-.25,H,'#afb8a2')
        return
    if k in ('staff_gate','side_gate'):
        rail_fence(d,(x,cz),(X,cz),h,obj['height_m'],True)
        sx,sy=project(X-.2,cz,h+obj['height_m'])
        d.ellipse((sx-3,sy-3,sx+3,sy+3),fill='#f19870')
        return
    if k in ('booth','ticket_booth','customer_service'):
        solid(d,r,h,h+.85,'#8e8970')
        rail_fence(d,(x,z),(X,z),h+.85,1.65,True)
        rail_fence(d,(X,z),(X,Z),h+.85,1.65,True)
        rail_fence(d,(x,Z),(X,Z),h+.85,1.65,True)
        wire(d,(x,z,H),(x,Z,H),'#c5b78a',4)
        return
    if k in ('oil_pan','mat','rubber_mat','sump','culvert','cable_trench','safety_line','hatch','riser_hatch'):
        colour='#252f32' if k in ('mat','rubber_mat','oil_pan') else '#294849'
        floor(d,r,h+.03,colour,'#7f9b8d')
        if k not in ('mat','rubber_mat'):
            for n in range(math.ceil(z),math.ceil(Z)):
                wire(d,(x,n,h+.05),(X,n,h+.05),'#617b73',2)
        return
    if k in ('busbar','copper_busbar'):
        for t in (.25,.77):
            if X-x>Z-z:
                wire(d,(x,z+(Z-z)*t,H),(X,z+(Z-z)*t,H),'#cc9371',5)
            else:
                wire(d,(x+(X-x)*t,z,H),(x+(X-x)*t,Z,H),'#cc9371',5)
        return
    if 'sandbox' in k or 'suitcase' in k:
        solid(d,r,h,H,'#a96651' if 'sandbox' in k else '#8f725f','#d5ae8e')
        return
    if k in ('stairs','escalator','rail','track','train','car','train_car','train_door','cab','riser','underpass'):
        return
    if k=='camp':
        for i in range(3):
            a=x+(X-x)*i/3+.22
            solid(d,[a,z+.45,a+1.1,Z-.55],h+.03,h+.22,'#74765f')
            solid(d,[a,z+.45,a+1.1,z+.95],h+.16,h+.46,'#9b8a6b')
        solid(d,[X-1.3,Z-1,X-.4,Z-.26],h,h+.55,'#8f7763')
        return
    if k=='drain_wheel':
        solid(d,r,h,h+.37,'#6f7c6d')
        px,py=project(cx,cz,H)
        d.ellipse((px-10,py-10,px+10,py+10),outline='#e68e62',width=4)
        d.line((px-8,py-7,px+8,py+7),fill='#d39a71',width=2)
        d.line((px+8,py-7,px-8,py+7),fill='#d39a71',width=2)
        return
    if k in ('desk','workbench'):
        for xx in (x+.1,X-.45):
            for zz in (z+.1,Z-.45):
                solid(d,[xx,zz,xx+.35,zz+.35],h,H-.16,'#71817b')
        solid(d,r,H-.18,H,'#aa9c7d')
        solid(d,[x+.5,z+.3,x+1.2,z+.8],H,H+.23,'#667c74')
        return
    if k in ('lightbox','vending','ticket_machine'):
        solid(d,r,h,H,'#6d8581')
        if X-x>=Z-z:
            pane(d,(x+.17,Z),(X-.17,Z),h+.28,H-.18,'#c3ad7c')
        else:
            pane(d,(X,z+.17),(X,Z-.17),h+.28,H-.18,'#9bc1ab')
        return
    equipment(d,{**obj,'kind':mapped.get(k,k)})


def draw_scene(d, spec):
    # Floors are horizontal sections. Draw shared walls and equipment in depth order.
    for zone in sorted(spec['zones'],key=lambda q:sum(q['rect'][:2])):
        if zone['id']!='A9':
            room_floor(d,zone['rect'],zone['elevation_m'],zone['id'])
    for rail in spec['rails']:
        rails(d,rail)
    tactile=next(f for f in spec['fixtures'] if f['kind']=='tactile_strip')
    x,z,X,Z=tactile['rect']
    floor(d,[x,z,X,Z],.04,'#d7b65a')
    for zz in range(math.ceil(z),math.ceil(Z)):
        floor(d,[(x+X)/2,zz,X,zz+.48],.07,'#384849')
    queue=[]
    def add(depth, fn, *args):
        queue.append((depth,fn,args))
    for wall in spec['walls']:
        x,z=wall['a']
        X,Z=wall['b']
        parts=max(1,math.ceil(math.hypot(X-x,Z-z)/4))
        for i in range(parts):
            a,b=i/parts,(i+1)/parts
            left=[x+(X-x)*a,z+(Z-z)*a]
            right=[x+(X-x)*b,z+(Z-z)*b]
            add((sum(left)+sum(right))/2,draw_wall,{**wall,'a':left,'b':right})
    for obj in spec['fixtures']:
        if obj['zone']=='A9':
            continue
        x,z,X,Z=obj['rect']
        add((x+X+z+Z)/2,draw_fixture,obj)
    for p in spec['portals']:
        x,z,_=p['anchor']
        add(x+z+.2,draw_portal,p)
    train=spec['train']
    doors=[r['rect'] for r in train['doors']]
    for i,car in enumerate([train['cab'],*sorted(train['cars'],key=lambda c:c['rect'][1])]):
        x,z,X,Z=car['rect']
        add((x+X+z+Z)/2,draw_car,car['rect'],i==0,doors)
    for door in train['doors']:
        x,z,X,Z=door['rect']
        add((x+X+z+Z)/2,floor,door['rect'],.02,'#afaa88')
    for x in (134,142):
        for z in (0,104):
            add(x+z,front_signal_portal,x,z)
    for _,fn,args in sorted(queue,key=lambda e:e[0]):
        fn(d,*args)


def chip(d,point,code,name,accent):
    x,y=point
    cf,nf=font(26,True),font(29)
    width=round(d.textlength(code,font=cf)+d.textlength(name,font=nf)+49)
    left=x-width//2
    d.rectangle((left,y-25,left+width,y+25),fill=DARK,outline=accent,width=2)
    d.rectangle((left,y-25,left+5,y+25),fill=accent)
    d.text((left+16,y),code,font=cf,fill=accent,anchor='lm')
    d.text((left+30+d.textlength(code,font=cf),y),name,font=nf,fill=IVORY,anchor='lm')


def badge(d,point,code,offset,size=23,ink='#e8c382'):
    x,y=point
    X,Y=x+offset[0],y+offset[1]
    f=font(size,True)
    w=round(d.textlength(code,font=f)/2+7)
    h=round(size*.68)
    d.line([(x,y),(X,Y)],fill=DARK,width=4)
    d.line([(x,y),(X,Y)],fill=ink,width=2)
    d.ellipse((x-3,y-3,x+3,y+3),fill=ink)
    d.rectangle((X-w,Y-h,X+w,Y+h),fill=DARK,outline=ink,width=2)
    d.text((X,Y),code,font=f,fill=ink,anchor='mm')


def draw_cross_section(d,x,y):
    # Orthographic engineering detail through both rail beds. Separate scales
    # here make the 2.4 m railhead-to-passage-floor distance legible.
    d.text((x,y),'双轨下穿断面',font=font(38),fill=IVORY)
    d.text((x,y+55),'S11  /  S12',font=font(24,True),fill=AMBER)
    d.text((x+191,y+57),'东侧折梯展开',font=font(21),fill=PALE)
    x+=24
    y+=138
    xx=lambda meters: round(x+12*(meters-122))
    yy=lambda h: round(y-28*h)
    line=[(122,0),(130,0),(130,-1.8),(146,-1.8),(146,0),(154,0)]
    d.line([(xx(a),yy(b)) for a,b in line],fill='#cac9ab',width=5)
    d.polygon([(xx(a),yy(b)) for a,b in [(122,0),(129,-4.2),(147,-4.2),(154,0),(154,-.4),(147,-4.6),(129,-4.6),(122,-.4)]], fill='#7bc5bd')
    for a in (133.25,134.75,141.25,142.75):
        d.rectangle((xx(a)-2,yy(-1.8)-4,xx(a)+2,yy(-1.8)),fill='#e4ddd2')
    d.line([(xx(130),yy(-2.15)),(xx(146),yy(-2.15))],fill='#82a59d',width=3)
    for a,b in [(122,129),(147,154)]:
        for i in range(7):
            h=-.60*i if a==122 else -4.2+.6*i
            d.line((xx(a+i),yy(h),xx(a+i+1),yy(h)),fill='#c3bda0',width=3)
    d.text((xx(138),yy(-4.2)+18),'轨下通道  -4.2 m',font=font(23),fill=CYAN,anchor='mt')
    d.text((xx(138),yy(-1.8)-10),'轨顶  -1.8 m',font=font(22),fill=IVORY,anchor='mb')


def draw_admission_detail(d,spec,x,y):
    """Plan section of the two controlled frontages at a readable inspection scale."""
    scale=10
    width=52*scale
    d.text((x,y),'A1  /  安检与付费分界',font=font(34),fill=IVORY)
    d.text((x+width,y+8),'局部平面',font=font(21),fill=PALE,anchor='rt')
    y+=66

    def xy(a,b):
        return round(x+a*scale),round(y+b*scale)
    def box(r,colour,edge=None):
        d.rectangle((*xy(*r[:2]),*xy(*r[2:])),fill=colour,outline=edge)

    box([0,0,52,34],'#233339','#9cab9b')
    for w in spec['walls']:
        x1,z1=w['a'];x2,z2=w['b']
        if max(x1,x2)>52 or max(z1,z2)>34:
            continue
        colour={'glass':'#92c0bd','queue_rail':'#a9b9b2','sealed_shutter':'#cbb082'}.get(w['kind'],'#798e8e')
        d.line((xy(x1,z1),xy(x2,z2)),fill=colour,width=4)
    for f in spec['fixtures']:
        if f['zone']!='A1':
            continue
        k=f['kind']
        if k=='turnstile_lane':
            for r in f['solid_rects']:
                box(r,'#b8c6b3')
            box(f['closed_barrier_rect'],'#9bbbb1')
        elif k in ('booth','metal_detector'):
            for r in f['solid_rects']:
                box(r,'#578c8d','#a7c5b6')
        elif k in ('scanner','suitcase','security_desk','staff_gate'):
            box(f['rect'],'#bd966e' if k in ('scanner','suitcase','staff_gate') else '#7d8d84')
    points=[xy(*q) for q in spec['security']['serpentine_path']]
    dashed(d,points,'#dfbe7d',3,8,4)
    dashed(d,[points[-1],xy(14.8,28.7),xy(21,28.7),xy(21,33)],'#dfbe7d',3,8,4)
    dashed(d,[xy(21,28.9),xy(46,28.9),xy(46,33.2)],'#81b8b5',2,5,4)
    d.text(xy(31,7),'非付费区',font=font(19),fill=PALE,anchor='mm')
    d.text(xy(39,22),'客服亭',font=font(18),fill=IVORY,anchor='mm')
    d.text(xy(8.3,24.7),'X 光',font=font(16),fill=AMBER,anchor='mm')
    d.text(xy(19.4,25.9),'探测门',font=font(16),fill=IVORY,anchor='mm')
    for a,code in [(0,'0'),(8,'8'),(34,'34'),(44,'44'),(48,'48'),(52,'52 m')]:
        X,Y=xy(a,34)
        d.line((X,Y+2,X,Y+9),fill=AMBER,width=2)
        d.text((X,Y+12),code,font=font(16,True),fill=PALE,anchor='mt')
    d.text((x,y+34*scale+44),'横贯 52 m    玻璃隔断 · 十二检票通道 · 客服亭 · 上锁边门',font=font(18),fill=PALE)


def blueprint(spec):
    im=Image.new('RGB',SIZE,'#102128')
    d=ImageDraw.Draw(im)
    draw_scene(d,spec)
    for zone in spec['zones']:
        k=zone['id']
        chip(d,project(*ZONE_CARDS[k]),k,ZONE_SHORT[k],ACCENTS[k])
    for p in spec['portals']:
        badge(d,project(*p['anchor']),p['id'],DOOR_OFFSETS[p['id']])
    d.text((62,47),'零号站台',font=font(83),fill=IVORY)
    d.text((70,158),'全站建筑剖切轴测图',font=font(38),fill=PALE)
    d.text((72,226),'STATION ZERO   /   1999.11.29',font=font(24,True),fill=AMBER)
    d.text((SIZE[0]-75,58),'160 × 104 m',font=font(42,True),fill=IVORY,anchor='rt')
    d.text((SIZE[0]-75,122),'B1  /  B2  /  B3',font=font(27,True),fill=PALE,anchor='rt')
    draw_cross_section(d,75,SIZE[1]-480)
    draw_admission_detail(d,spec,SIZE[0]-935,196)
    x,y=850,SIZE[1]-260
    d.text((x,y),'轴测米尺',font=font(31),fill=IVORY)
    d.text((x,y+49),'1 m² = 32 × 16 px',font=font(25,True),fill=PALE)
    d.text((x,y+88),'1 m 高 = 20 px',font=font(24),fill=PALE)
    for n in range(10):
        xx,yy=x+n*16,y+150+n*8
        d.polygon([(xx,yy),(xx+16,yy+8),(xx+10,yy+11),(xx-6,yy+3)],fill=PALE if n<5 else AMBER)
    d.text((x+180,y+216),'10 m',font=font(19,True),fill=PALE)
    return im


def dashed(draw, points, colour, width=2, run=8, gap=5):
    phase=0.0
    cycle=run+gap
    for a,b in zip(points,points[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1]
        distance=math.hypot(dx,dy)
        if distance<.01:
            continue
        pos=0.
        while pos<distance:
            ink=phase<run
            end=min(distance,pos+(run if ink else cycle)-phase)
            if ink and end>pos:
                draw.line((a[0]+dx*pos/distance,a[1]+dy*pos/distance,
                           a[0]+dx*end/distance,a[1]+dy*end/distance),fill=colour,width=width)
            phase=round((phase+end-pos)%cycle,6)
            if phase>=cycle-1e-5:
                phase=0.
            pos=end


# Matched attachment points on the approved clean painting, in 0..1 image
# coordinates. The floor mesh is separate from the immutable metre coordinates.
# Registration was measured on a 1320 × 660 nearest-neighbour proof of the
# full illustration. This fixed calibration sheet is independent of print size.
ART_CONTROL = [
    ((0,0,3.2),(509,36)), ((0,34,3.2),(369,110)), ((0,62,3.2),(226,170)),
    ((52,0,3.2),(781,139)), ((80,0,0),(911,184)), ((108,0,1.2),(1065,248)),
    ((0,104,0),(28,279)), ((52,104,-2.8),(282,387)), ((108,104,-2.8),(569,500)),
    ((160,96,0),(890,597)), ((160,6,0),(1292,369)), ((130,96,0),(695,529)),
    ((129,11,0),(1126,333)), ((146.5,89,0),(873,556)), ((148,18,0),(1243,374)),
    ((21,34,3.2),(470,146)), ((41.5,46,3.2),(520,208)), ((52,53,2),(540,258)),
    ((60,34,0),(660,235)), ((52,72,0),(435,313)), ((52,90.5,0),(353,378)),
    ((80,16,0),(850,236)), ((98,30,1.2),(871,281)), ((78,74,0),(544,400)),
    ((108,50,0),(777,391)), ((122,11,0),(1090,310)), ((108,89,-2.8),(625,438)),
    ((134,26,0),(1096,361)), ((134,72,0),(831,492)),
    ((150.5,19.5,0),(1195,414)), ((96,9.5,1.2),(981,255)), ((120.5,55.5,0),(937,398)),
    ((13.5,17.5,3.2),(489,121)), ((37,39.5,3.2),(522,207)), ((4.5,40.5,3.2),(290,193)),
    ((9,67.5,0),(250,232)), ((39.5,67.5,0),(396,285)), ((83.5,94.5,-2.8),(484,451)),
    ((71,8.3,0),(840,192)), ((70,84,-2.8),(463,396)), ((94,6,1.2),(969,229)), ((39,96,0),(290,324)),
]
ART_PINS = {
    'A1':(610,110),'A2':(414,185),'A3':(669,305),'A4':(756,218),
    'A5':(245,285),'A6':(468,414),'A7':(929,256),'A8':(935,382),'A9':(973,419),'A10':(1105,477),
    'S1':(474,148),'S2':(520,208),'S3':(540,258),'S4':(660,235),
    'S5':(435,313),'S6':(353,378),'S7':(850,236),'S8':(871,281),
    'S9':(544,400),'S10':(777,391),'S11':(1090,310),'S12':(625,438),
    'ticket_booth':(571,177),'office_desk':(519,201),'washbasins':(475,299),
    'archive':(845,177),'switchboard':(243,216),'camp':(560,426),'crts':(986,243),
    'signal_booth':(889,375),'car_2':(951,424),'m04':(1198,391),
    'blood_case':(545,123),'lost_lockers':(291,176),'cistern':(497,304),'locker03':(751,174),
    'tooltable':(393,277),'spare_fuse':(351,250),'culvert':(473,443),'seats_1':(1025,395),
    'black_box':(1095,360),'Q1':(514,109),'Q2':(243,215),'Q3':(463,396),
    'Q4':(986,243),'Q5':(1200,391),
}
# The art's vertical-preserving rectification is applied to all surveyed
# locations before the automatic label layout or walking-course interpolation.
MASTER_WARP = (
    (0.911309803728552, 0.0, -13.826115001371733),
    (0.05917064290773452, 1.0121384818081232, -58.045684139746726),
    (-5.488254719767812e-05, 0.0, 1.0),
)


def measured_uv(point):
    x,y=point[0]*1668/1320,point[1]*943/660
    u,v,w=(a*x+b*y+c for a,b,c in MASTER_WARP)
    return u/w/1643,v/w/992


ROUTE_COLOURS={'M1':'#ffc078','M2':'#80ded1','IF':'#d2b5ff'}
PROOF_NAMES={'E01':'封站通知','E02':'末班签收单','E03':'洗手间血字','E04':'封站密档',
             'E05':'双路负荷铭牌','E06':'逆频录音笔','E07':'频段校准日志','E08':'信号亭交接簿',
             'E09':'乘客遗书','E10':'竖井检修铭牌'}
ITEM_NAMES=['血迹行李箱','旧单程票','员工通用钥匙','绝缘手套','断柄撬棍','车控室门禁卡',
            '高压绝缘钳','备用保险丝','M04 摇柄','打孔旧月票','黑匣子磁带','道岔覆写钥匙']
PUZZLE_NAMES=['安检 X 光机','双路配电总控盘','手动泄压阀','43.2 Hz 广播台','M04 液压逃生门']


def image_uv(point):
    u,v=project(*point)
    ref=(u/SIZE[0],v/SIZE[1])
    if not ART_CONTROL:
        return ref
    # Interpolating the residual at nearby surveyed landmarks preserves local
    # scale between them. Exact matches use their observed image coordinates.
    samples=[]
    for world,measured in ART_CONTROL:
        observed=measured_uv(measured)
        a,b=project(*world)
        ideal=(a/SIZE[0],b/SIZE[1])
        dist=(ref[0]-ideal[0])**2+((ref[1]-ideal[1])*.6)**2
        if dist<1e-11:
            return observed
        samples.append((dist,observed[0]-ideal[0],observed[1]-ideal[1]))
    close=sorted(samples)[:6]
    weighted=[(1/dist**1.5,du,dv) for dist,du,dv in close]
    total=sum(i[0] for i in weighted)
    return (ref[0]+sum(k*du for k,du,dv in weighted)/total,
            ref[1]+sum(k*dv for k,du,dv in weighted)/total)


def art_xy(obj,world,size):
    uv=measured_uv(ART_PINS[obj]) if obj in ART_PINS else image_uv(world)
    return tuple(round(a*b) for a,b in zip(uv,size))


def pin_layout(entries,size):
    # Prioritize zone names and portals. Test candidate labels against every
    # previous label and all marker heads; use nearby low-density positions.
    width,height=size
    taken=[]
    output=[]
    anchors=[(x,y) for _,x,y,*_ in entries]
    for ident,x,y,label,colour,size_px,group in entries:
        face=font(size_px,group!='zone')
        left,top,right,bottom=face.getbbox(label)
        hw=(right-left)//2+(11 if group=='zone' else 6)
        hh=size_px//2+5
        proposals=[]
        for radius in (22,38,58,84,114,148,190):
            for ax,ay in ((0,-1),(1,-.55),(-1,-.55),(0,1),(1,.55),(-1,.55),(1,0),(-1,0)):
                xx=round(x+ax*(radius+hw*.5))
                yy=round(y+ay*radius)
                box=(xx-hw,yy-hh,xx+hw,yy+hh)
                if box[0]<4 or box[2]>width-4 or box[1]<4 or box[3]>height-4:
                    continue
                overlaps=sum(max(0,min(box[2]+4,b[2])-max(box[0]-4,b[0]))*
                             max(0,min(box[3]+4,b[3])-max(box[1]-4,b[1])) for b in taken)
                covered=sum(box[0]-4<=tx<=box[2]+4 and box[1]-4<=ty<=box[3]+4 for tx,ty in anchors)
                score=math.dist((x,y),(xx,yy))+overlaps*20+covered*190
                proposals.append((score,box,xx,yy))
        _,box,xx,yy=min(proposals)
        taken.append(box)
        output.append((box,(x,y),(xx,yy),label,colour,face,group))
    return output


def draw_world_pins(im,spec):
    w,h=im.size
    entries=[]
    def mark(ident,world,label,colour,size,group):
        x,y=art_xy(ident,world,(w,h))
        entries.append((ident,x,y,label,colour,size,group))
    for zone in spec['zones']:
        zid=zone['id']
        level=zone['floor']+' ' if zid in ('A1','A2','A3','A5','A6','A8') else ''
        mark(zid,ZONE_CARDS[zid],zid+'  '+level+ZONE_SHORT[zid],ACCENTS[zid],28,'zone')
    for p in spec['portals']:
        mark(p['id'],p['anchor'],p['id'],AMBER,22,'portal')
    for p in spec['puzzle_stations']:
        mark(p['id'],p['anchor'],p['id'],CYAN,22,'puzzle')
    # Group inventory inside the same physical cabinet/console to prevent
    # duplicate pins. All pins point at their container; the index names its contents.
    grouped={}
    for collection in ('evidence','key_items'):
        for obj in spec[collection]:
            grouped.setdefault(obj['fixture'],[]).append(obj)
    for group in grouped.values():
        item=group[0]
        codes='·'.join(i['id'] for i in group)
        mark(item['fixture'],item['anchor'],codes,'#edd6b2',18,'collection')
    placed=pin_layout(entries,im.size)
    draw=ImageDraw.Draw(im)
    for box,anchor,center,label,colour,face,group in placed:
        x,y=anchor
        tx=max(box[0],min(box[2],x));ty=max(box[1],min(box[3],y))
        draw.line((x,y,tx,ty),fill='#142527',width=4)
        draw.line((x,y,tx,ty),fill=colour,width=2)
        draw.ellipse((x-3,y-3,x+3,y+3),fill=colour)
    for box,anchor,center,label,colour,face,group in placed:
        draw.rounded_rectangle(box,3,fill='#14262c',outline=colour,width=2 if group=='zone' else 1)
        draw.text(center,label,font=face,fill=colour,anchor='mm')


def terrain_key(draw,x,y,colour,title):
    draw.rectangle((x,y+9,x+28,y+13),fill=colour)
    draw.text((x+41,y),title,font=font(24),fill=IVORY)


def index_text(d,x,y,text,size=23,ink=PALE):
    d.text((x,y),text,font=font(size),fill=ink)


def route_card(sheet, origin, size, master, item, route_index):
    x,y=origin
    w,h=size
    d=ImageDraw.Draw(sheet)
    code=item['id']
    colour=ROUTE_COLOURS[code]
    d.line((x,y,x+w,y),fill=colour,width=4)
    title={'M1':'逆频斩杀离站','M2':'管廊手摇脱出','IF':'1999 黑匣子对质'}[code]
    index_text(d,x,y+16,code,30,colour)
    index_text(d,x+75,y+14,title,31,IVORY)
    iw=w-10
    ih=round(iw*master.height/master.width)
    inset=master.resize((iw,ih),Image.Resampling.LANCZOS)
    inset=Image.blend(inset,Image.new('RGB',inset.size,'#122329'),.34)
    q=ImageDraw.Draw(inset)
    course=[art_xy('',p,inset.size) for p in item['path']]
    if len(course)>1:
        # A dashed course lies beneath the surface. In particular it does not
        # suggest a deck spanning either running rail in the eastern sector.
        for n,(a,b) in enumerate(zip(course,course[1:])):
            u,v=item['path'][n:n+2]
            underground=min(u[2],v[2]) < -3.8 and max(u[0],v[0])>=108
            if underground:
                dashed(q,[a,b],'#142830',5,6,4)
                dashed(q,[a,b],colour,2,6,4)
            else:
                q.line([a,b],fill='#183037',width=5)
                q.line([a,b],fill=colour,width=2)
        distance=0.
        for n,(a,b) in enumerate(zip(course,course[1:])):
            u,v=item['path'][n:n+2]
            dx,dy=b[0]-a[0],b[1]-a[1]
            l=math.hypot(dx,dy)
            distance+=l
            if distance<80 or l<5 or min(u[2],v[2]) < -3.8:
                continue
            distance=0.
            px,py=(a[0]+b[0])/2,(a[1]+b[1])/2
            ux,uy=dx/l,dy/l
            q.polygon([(px+ux*6,py+uy*6),(px-ux*4-uy*4,py-uy*4+ux*4),
                       (px-ux*4+uy*4,py-uy*4-ux*4)],fill=colour)
        for point,end in [(course[0],False),(course[-1],True)]:
            px,py=point
            q.ellipse((px-5,py-5,px+5,py+5),outline=colour,fill=colour if end else DARK,width=2)
    sheet.paste(inset,(x+5,y+70))
    lines=[
        ['取钥匙与绝缘手套 → 配电取保险丝 → 刷卡进入 OCC',
         '逆频压制 → 站台决战 → 返回配电 → 北地道电动离站'],
        ['开高压防火门 → 取绝缘钳 → 进入泵房泄压',
         '渠底取摇柄 → 南地道下穿双轨 → M04 手摇防守 8 秒'],
        ['取签收单与密档 → 配电取保险丝 → 登车搜驾驶室',
         '携磁带返回已供电 OCC → 播放停运指令，解除封锁'],
    ][route_index]
    for i,line in enumerate(lines):
        index_text(d,x+6,y+ih+79+i*36,line,25,PALE)


def annotate(spec):
    master=Image.open(OUT/'station_zero_full_map.png').convert('RGB')
    panel_w=2400
    panel_h=round(panel_w*master.height/master.width)
    art=master.resize((panel_w,panel_h),Image.Resampling.LANCZOS)
    draw_world_pins(art,spec)
    total_w=3216
    top=115
    card_w=(total_w-142)//3
    card_h=round((card_w-10)*master.height/master.width)+187
    header_h=max(panel_h+top+42,1400)
    sheet=Image.new('RGB',(total_w,header_h+card_h+40),'#112228')
    sheet.paste(art,(26,top))
    d=ImageDraw.Draw(sheet)
    index_text(d,35,21,'零号站台',56,IVORY)
    index_text(d,300,42,'十区通行与线索索引',32,PALE)
    d.text((total_w-36,48),'1999.11.29    /    160 × 104 m',font=font(29,True),fill=AMBER,anchor='rt')
    d.line((32,95,total_w-32,95),fill='#546a68',width=2)
    x=2470
    y=top+8
    terrain_key(d,x,y,AMBER,'受控接缝')
    for idx,p in enumerate(spec['portals']):
        col=idx//6
        row=idx%6
        index_text(d,x+col*356,y+50+row*37,p['id']+'  '+p['name'],20,PALE)
    y+=300
    terrain_key(d,x,y,CYAN,'物理机关')
    for idx,p in enumerate(spec['puzzle_stations']):
        index_text(d,x+(idx%2)*357,y+50+(idx//2)*37,p['id']+'  '+PUZZLE_NAMES[idx],22,CYAN)
    y+=198
    terrain_key(d,x,y,'#e3cd9f','证据原件')
    for idx,p in enumerate(spec['evidence']):
        index_text(d,x+(idx//5)*357,y+52+(idx%5)*37,p['id']+'  '+PROOF_NAMES[p['id']],22)
    y+=273
    terrain_key(d,x,y,'#e3cd9f','关键道具')
    for idx,p in enumerate(spec['key_items']):
        index_text(d,x+(idx//6)*357,y+52+(idx%6)*37,p['id']+'  '+ITEM_NAMES[idx],22)
    y+=312
    index_text(d,x,y,'双轨轨顶  -1.8 m',23)
    index_text(d,x,y+38,'北、南通道地板  -4.2 m',23)
    index_text(d,x,y+76,'路线图的虚线段表示轨下通行。',21)
    for i,r in enumerate(spec['routes']):
        route_card(sheet,(32+i*(card_w+37),header_h),(card_w,card_h),master,r,i)
    return sheet


def check_route_clearance(spec):
    """Intersect whole walk segments with furniture and walls at their floor elevation."""
    solid=[]
    for f in spec['fixtures']:
        if f['placement'] in ('floor','overhead','wall_mounted'):
            continue
        if f['kind'] in ('tactile_strip','oil_pan','hatch','culvert'):
            continue
        for x,z,X,Z in f.get('solid_rects',[f['rect']]):
            base=f['elevation_m']
            solid.append((f['id'],(x,z,base-.01),(X,Z,base+f['height_m'])))
    for w in spec['walls']:
        x,z=w['a']; X,Z=w['b']
        solid.append((w['id'],(min(x,X)-.035,min(z,Z)-.035,w['base_m']-.01),
                      (max(x,X)+.035,max(z,Z)+.035,w['base_m']+w['height_m'])))
    for route in spec['routes']:
        for a,b in zip(route['path'],route['path'][1:]):
            for name,lo,hi in solid:
                enter,exit_at=0.,1.
                for v,u,l,h in zip(a,b,lo,hi):
                    if v==u:
                        if v<=l or v>=h:
                            exit_at=-1.
                            break
                    else:
                        t0,t1=sorted(((l-v)/(u-v),(h-v)/(u-v)))
                        enter=max(enter,t0)
                        exit_at=min(exit_at,t1)
                    if enter>=exit_at:
                        break
                assert enter+1e-8>=exit_at,(route['id'],name,a,b)


def check_security_flood(spec):
    """Quarter-metre occupancy from physical walls, screens, lanes and booth cells."""
    scale=4
    common=Image.new('L',(52*scale,62*scale),0)

    def fill(im,rect,margin=.10):
        x,z,X,Z=rect
        box=(math.ceil((x-margin)*scale-.5),math.ceil((z-margin)*scale-.5),
             math.ceil((X+margin)*scale-.5)-1,math.ceil((Z+margin)*scale-.5)-1)
        if box[2]>=box[0] and box[3]>=box[1]:
            ImageDraw.Draw(im).rectangle(box,fill=255)

    for w in spec['walls']:
        a,b=w['a'],w['b']
        fill(common,(min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])),.16)
    fill(common,(40,46,43,46),.16)  # S2 stays locked throughout the admission test.
    gates={}
    detector=None
    for f in spec['fixtures']:
        if f['zone'] not in ('A1','A2'):
            continue
        key=f['id']
        if key=='staff_gate':
            gates[key]=f['rect']
            continue
        if f['kind']=='metal_detector':
            detector=f['rect']
        if f['kind']=='turnstile_lane':
            gates[key]=f['closed_barrier_rect']
        for r in f.get('solid_rects',[f['rect']]):
            fill(common,r)
    spawn=tuple(int(n*scale) for n in spec['security']['spawn'][:2])
    for screened in (False,True):
        for opened in [None,*gates]:
            trial=common.copy()
            if not screened:
                fill(trial,detector)
            for gate,barrier in gates.items():
                if gate!=opened:
                    fill(trial,barrier)
            ImageDraw.floodfill(trial,spawn,128)
            def reached(x,z):
                return trial.getpixel((int(x*scale),int(z*scale)))==128
            assert reached(20,28)==screened,(screened,opened,'queue exit')
            assert reached(27.5,44)==bool(screened and opened),(screened,opened,'paid hall')
            assert not reached(38.5,39.5),(screened,opened,'staff back office')


def validate(spec):
    def ids(collection,prefix,count):
        assert [o['id'] for o in spec[collection]]==[f'{prefix}{n}' for n in range(1,count+1)],collection
    ids('zones','A',10)
    ids('portals','S',12)
    ids('puzzle_stations','Q',5)
    assert [e['id'] for e in spec['evidence']]==[f'E{i:02}' for i in range(1,11)]
    assert [e['id'] for e in spec['key_items']]==[f'K{i:02}' for i in range(1,13)]
    assert [e['id'] for e in spec['loot_caches']]==[f'L{i:02}' for i in range(1,9)]
    zones={z['id']:z for z in spec['zones']}
    fixture_ids={f['id'] for f in spec['fixtures']}|{c['id'] for c in spec['train']['cars']}
    for objects in ('evidence','key_items','loot_caches','puzzle_stations'):
        for item in spec[objects]:
            x,z,_=item['anchor']
            left,near,right,far=zones[item['zone']]['rect']
            assert left<=x<right and near<=z<far and item['fixture'] in fixture_ids,item['id']
    assert spec['units']['extent_tiles']==[160,104]
    assert spec['units']['basis_px']=={'east':[16,8],'south':[-16,8],'up':[0,-20]}
    for section in ('funnel_barrier','paid_barrier'):
        segments=spec['security'][section]
        last=0
        for segment in segments:
            start,end=segment['span']
            assert start==last and end>start,section
            last=end
        assert last==52,section
    lanes=sorted((f['rect'] for f in spec['fixtures'] if f['kind']=='turnstile_lane'),key=lambda r:r[0])
    assert len(lanes)==12 and lanes[0][0]==8 and lanes[-1][2]==34
    assert all(abs(a[2]-b[0])<.002 for a,b in zip(lanes,lanes[1:]))
    for z,x1,x2,kind in ((62,0,52,'concrete'),(34,80,108,'armored_glass')):
        spans=sorted((min(w['a'][0],w['b'][0]),max(w['a'][0],w['b'][0])) for w in spec['walls']
                     if w['kind']==kind and w['a'][1]==w['b'][1]==z)
        assert all(any(a<=n+.5<b for a,b in spans) for n in range(x1,x2)),(z,kind)
    doors=spec['portals']
    assert {p['id'] for p in doors if 'A5' in p['zones']}=={'S5','S6'}
    assert {p['id'] for p in doors if 'A7' in p['zones']}=={'S7','S8'}
    assert not any(f['kind'] in ('bench','escalator','public_stairs') for f in spec['fixtures'] if f['zone']=='A5')
    assert len([f for f in spec['fixtures'] if f['zone']=='A5' and f['kind']=='transformer'])==6
    assert [r['rect'] for r in spec['rails']]==[[130,0,138,104],[138,0,146,104]]
    assert all(r['elevation_m']==-1.8 for r in spec['rails'])
    cross=spec['envelope']['track_section']
    assert cross['underpass_ceiling_m']<cross['formation_underside_m']<cross['railhead_m']
    assert abs(cross['underpass_ceiling_m']-cross['underpass_floor_m']-cross['usable_headroom_m'])<1e-6
    for f in spec['fixtures']:
        x,z,X,Z=f['rect']
        if X>130 and x<146:
            assert f['zone']=='A9' and 131<=x<X<=137 and 24<=z<Z<=72,f['id']
    for p in doors:
        for a,b in zip(p['path'],p['path'][1:]):
            if min(a[0],b[0])<146 and max(a[0],b[0])>130:
                assert p['id'] in ('S11','S12') and a[2]==b[2]==-4.2,p['id']
    train=spec['train']
    assert len(train['cars'])==3 and len(train['doors'])==6 and train['cab']['rect'][1]==24
    for car in train['cars']:
        assert sum(car['rect'][1]<=d['rect'][1]<d['rect'][3]<=car['rect'][3] for d in train['doors'])==2
    assert [r['id'] for r in spec['routes']]==['M1','M2','IF']
    for route in spec['routes']:
        state={'power:'+x for x in spec['security']['first_visit']['initial_power']}
        for step in route['steps']:
            assert set(step['requires'])<=state,(route['id'],step['n'],step['action'])
            if 'replace_power' in step:
                state={k for k in state if not k.startswith('power:')}
            assert step['at']==route['path'][step['path_range'][1]]
            state.update(step['produces'])
            assert sum(k.startswith('power:') for k in state)<=2
        assert 'ending:'+route['id'] in state,route['id']
        if route['id']=='M2':
            assert all(step['zone_after'] not in ('A8','A9') for step in route['steps'])
        if route['id']=='IF':
            assert route['steps'][-1]['zone_after']=='A7' and {'E02','E04','K11'}<=state


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--annotate',action='store_true',help='render routes and the geographic index on the painted master')
    mode.add_argument('--check',action='store_true',help='verify layout and compare both PNGs with an in-memory rebuild')
    args=parser.parse_args()
    spec=json.loads(SPEC.read_text(encoding='utf-8'))
    validate(spec)
    jobs=[('station_zero_topology_plan.png',blueprint),('station_zero_full_map_annotated.png',annotate)]
    if args.check:
        if not __debug__:
            raise RuntimeError('Run --check without Python optimization to enable assertions.')
        check_security_flood(spec)
        check_route_clearance(spec)
        for name,render in jobs:
            actual=Image.open(OUT/name).convert('RGB')
            expected=render(spec)
            assert actual.size==expected.size and not ImageChops.difference(expected,actual).getbbox(),name
        print('PASS · 10 zones, 12 portals, 5 puzzles, 12 key items, 10 exhibits, 8 caches, 3 endings. Both renderings match.')
        return
    name,render=jobs[int(args.annotate)]
    result=render(spec)
    result.save(OUT/name)
    print(f'{name}  {result.width} × {result.height}')


if __name__=='__main__':
    main()

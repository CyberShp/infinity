#!/usr/bin/env python3
"""Bake the continuous, hand-laid isometric B2 platform in nearest-neighbour strips."""

from __future__ import annotations

import argparse
import json
from math import ceil, cos, floor, pi, sin
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from build_b2_pixel_assets import DEFAULT_OUT, normal_map

# The atlas keeps only the diagonal corridor occupied by the camera. Each strip is
# cut from the same full-resolution painting, so rails remain continuous at joins.
X_ORIGIN, Y_ORIGIN = -256, -1030
STRIP, STRIPS, BAND_HEIGHT = 512, 7, 1248
CANVAS = (STRIP * STRIPS, 2880)
START, END = 0, 2600
FAR_WALL = -47


def pixel_round(value):
    return floor(value + .5) if value >= 0 else ceil(value - .5)


def project(u, v, z=0):
    x = u + (v - 172) + 160
    y = 1020 - .5 * u + .5 * (v - 172) - z
    return pixel_round(x) - X_ORIGIN, pixel_round(y) - Y_ORIGIN


def tint(rgb, n):
    return tuple(max(0, min(255, round(k + n))) for k in rgb)


class Surface:
    def __init__(self):
        self.image = Image.new('RGB', CANVAS, '#1d2c32')
        self.height = Image.new('L', CANVAS, 122)
        self.paint = ImageDraw.Draw(self.image)
        self.relief = ImageDraw.Draw(self.height)

    def polygon(self, pts, color, h=None):
        xy = [project(*p) for p in pts]
        self.paint.polygon(xy, fill=color)
        if h is not None:
            self.relief.polygon(xy, fill=h)

    def line(self, pts, color, h=None, w=1):
        xy = [project(*p) for p in pts]
        self.paint.line(xy, fill=color, width=w)
        if h is not None:
            self.relief.line(xy, fill=h, width=w)

    def floor(self, a, b, c, d, color, h=None, z=0):
        self.polygon([(a,b,z), (c,b,z), (c,d,z), (a,d,z)], color, h)

    def wall(self, a, b, v, low, high, color, h=None):
        self.polygon([(a,v,low), (b,v,low), (b,v,high), (a,v,high)], color, h)


def painted_walls(s, rng):
    v = FAR_WALL
    s.wall(-800, 3600, v, -5, 510, '#2d3c41')
    for row in range(13):
        z = row*27
        for u in range(-800 - 40*(row%2), 3560, 80):
            base = tint((43,58,62), rng.randrange(-5,5) - min(row,7))
            s.wall(u, u+80, v, z, z+27, base, 124)
            s.line([(u,v,z+1),(u+80,v,z+1)], tint(base,-8), 110)
            s.line([(u,v,z+1),(u,v,z+27)], tint(base,-6), 114)
            for _ in range(3):
                xx, zz = u+rng.randrange(4,76), z+rng.randrange(5,25)
                s.wall(xx,xx+rng.randrange(1,4),v,zz-rng.randrange(2,12),zz,tint(base,-4))
    s.wall(-800,3600,v,0,12,'#203036',112)
    s.line([(-800,v,12),(3600,v,12)], '#415151',136)
    # Continuous brackets and water lines visually tie the individual bays together.
    for z in (63, 70, 136):
        s.line([(-800,v,z),(3580,v,z)], '#15272c', 107, 3)
        s.line([(-800,v,z+1),(3580,v,z+1)], '#465352', 138)
        for u in range(-784,3560,42):
            s.wall(u,u+2,v,z-2,z+3,'#455052',144)
    for i, u in enumerate(range(-490, 3570, 166)):
        # Fan-shaped masonry voussoirs surrounding a dark railway recess.
        x, r, spring = u+56, 35, 42
        def arc(rad, rise):
            return [(x-rad*cos(k*pi/18), v, spring+rise*sin(k*pi/18)) for k in range(19)]
        s.polygon([(x-r-8,v,0), *arc(r+8,37), (x+r+8,v,0)], '#1a292d', 109)
        s.polygon([(x-r-6,v,0), *arc(r+6,35), (x+r+6,v,0)], '#445254', 136)
        s.polygon([(x-r,v,0), *arc(r,29), (x+r,v,0)], '#132126', 95)
        for k in range(1,11):
            theta = k*pi/11
            s.line([(x-(r+.2)*cos(theta),v,spring+30*sin(theta)),
                    (x-(r+6)*cos(theta),v,spring+35*sin(theta))], '#2a383b', 115)
        s.line([(x-r+3,v,0),*[(q+3,b,c-2) for q,b,c in arc(r-1,27)]], '#1c2d30',104,2)
        s.wall(x-28,x+29,v,0,4,'#27393b',114)
        if i%3 == 0:
            for off in range(-24,27,5):
                s.wall(x+off,x+off+1,v,1,50,'#233337',119)
            for z in (9,30,49):
                s.line([(x-24,v,z),(x+27,v,z)], '#344447',125)
        else:
            for step in range(4):
                s.line([(x-26+step*2,v,3+step*3),(x+22-step,v,3+step*3)], '#2c3c3e',118)
            s.wall(x+15,x+17,v,16,50,'#233134',119)
        # The spare pier is staggered in depth across the platform wall.
        p = u+108
        s.wall(p,p+13,v,0,195,'#354548',130)
        s.wall(p,p+3,v,0,195,'#516062',141)
        s.wall(p+10,p+15,v,0,195,'#243238',103)
        for z in (8,55,97):
            s.wall(p-1,p+14,v,z,z+2,'#28373b',111)
        if i%2 == 0:
            # Metal-framed enamel map and a porcelain strip light above it.
            s.wall(p+23,p+53,v,26,47,'#142329',108)
            s.wall(p+25,p+51,v,28,45,'#69716a',128)
            s.wall(p+26,p+50,v,39,44,'#65584c')
            for _ in range(9):
                e = rng.randrange(27,48)
                s.wall(p+e,p+e+rng.randrange(1,6),v,30+rng.randrange(6),33+rng.randrange(6),'#414c4c')
            s.wall(p+26,p+50,v,55,60,'#18292d',124)
            s.wall(p+28,p+49,v,57,59,'#cbb386',135)
            s.line([(p+29,v,58),(p+48,v,58)], '#f5d7a0')
        else:
            s.wall(p+25,p+48,v,24,44,'#1c3035',109)
            for z in range(25,43,3):
                s.line([(p+26,v,z),(p+46,v,z)], '#415051',135)


def rail_bed(s, rng, center, foreground):
    z = -24
    bed = (33,41,43) if foreground else (38,46,47)
    s.floor(-650,center-62,3400,center+65,bed,113,z)
    stone_colors = [(40,46,47),(49,52,49),(42,48,49),(31,39,43),(50,54,54),(56,55,49)]
    for _ in range(17300):
        u, v = rng.randint(-640,3390), center+rng.randint(-60,60)
        w, d = rng.choices((1.1,2,3.3,4), (5,6,3,1))[0], rng.choice((.7,1.1,1.7,2))
        c = rng.choice(stone_colors)
        s.polygon([(u-w,v,z),(u-w*.3,v-d,z),(u+w*.6,v-d,z),(u+w,v,z),(u+w*.4,v+d,z)], c, rng.randrange(108,125))
        if w > 3 and rng.randrange(3)==0:
            s.line([(u-w*.5,v-d,z),(u+w*.4,v-d,z)],tint(c,8),131)
    for idx, u in enumerate(range(-645,3390,13)):
        v, w = center+rng.choice((-1,0,0,0,1)), rng.choice((3.8,4.1,4.8))
        jitter = rng.choice((-1,0,0,1))
        timber=tint((61,54,47),rng.randint(-6,5))
        s.floor(u-1,v-29,u+w+2,v+31,'#192227',102,z)
        s.polygon([(u,v-31,z),(u+w,v-31,z),(u+w+jitter,v+28,z),(u+jitter,v+28,z)],timber,136)
        s.line([(u,v-30,z),(u+jitter,v+27,z)],tint(timber,14),145)
        for _ in range(5):
            a,b = rng.uniform(.4,w), rng.randrange(-27,24)
            s.line([(u+a,v+b,z),(u+a+.4,v+b+rng.randrange(2,7),z)],tint(timber,-9),124)
        for side in (-18,18):
            rv = center+side
            s.floor(u-1,rv-4,u+w+1,rv+4,'#292b29',126,z)
            s.floor(u,rv+2,u+2,rv+4,'#766b58',146,z)
    for side in (-18,18):
        v = center+side
        s.floor(-645,v-1.4,3400,v+3.5,'#1a2327',115,z)
        s.floor(-645,v-1.7,3400,v+1.9,'#685746',141,z)
        s.line([(-645,v-.9,z),(3400,v-.9,z)],'#93928a',151)
        s.line([(-645,v+.5,z),(3400,v+.5,z)],'#564d44',138)
        for u in range(-611,3390,102):
            s.floor(u,v-1.5,u+1.7,v+2,'#2e3639',112,z)
            s.line([(u-4,v+2,z),(u+6,v+2,z)],'#776b5c',140,2)
            s.line([(u+5,v-1,z),(u+rng.randint(9,24),v-1,z)],'#b4ada0',155)
    if foreground:
        for side in (48,52):
            s.line([(-645,center+side,z),(3400,center+side,z)],'#16262c',108,3)
            s.line([(-645,center+side-.8,z),(3400,center+side-.8,z)],'#4b5350',133)


def platform_fascia(s, rng, a, end, back, front, depth):
    # The island shows its near face and its west end face. Both project vertically.
    s.polygon([(a,back,0),(a,front,0),(a,front,-depth),(a,back,-depth)], '#405355',128)
    for v in range(back,front,15):
        s.line([(a,v,0),(a,v,-depth)],'#1c2b30',103)
        s.line([(a,v+1,-3),(a,v+1,-depth+2)],'#3c4b4a',133)
    s.wall(a,end,front,-depth,0,'#324345',125)
    for u in range(a,end,36):
        hi=min(u+36,end)
        mid=tint((41,53,55),rng.randrange(-4,6))
        s.wall(u,hi,front,-depth,-2,mid,125)
        s.line([(u,front,-depth),(u,front,0)],'#1c2c30',108)
        s.wall(u,hi,front,-8,-5,tint(mid,-9),112)
        for _ in range(5):
            x=rng.uniform(u,hi)
            z0=rng.randrange(5,11)
            s.wall(x,min(hi,x+rng.randrange(1,5)),front,-rng.randrange(z0+2,depth+1),-z0,tint(mid,-rng.randrange(4,10)))
        if (u-a)//36%3==1:
            s.wall(u+5,min(u+29,hi),front,-depth+4,-12,'#1d292d',109)
            s.line([(u+6,front,-depth+5),(min(u+28,hi),front,-depth+5)],'#465350',127)
            for x in range(u+9,min(u+28,hi),4):
                s.wall(x,x+1,front,-depth+6,-13,'#283639',117)
    s.wall(a,end,front,-3,0,'#303d3d',115)
    s.line([(a,front,-depth),(end,front,-depth)],'#18252b',102,2)
    for u in range(a,end-7,12):
        section=(u-a)//108
        if section%4 in (0,3):
            s.polygon([(u,front,0),(u+6,front,0),(u+9,front,-4),(u+3,front,-4)],'#a88650',132)


# Sizes follow the B2 art ruler: each metre spans 16 units on either world axis.
GROUND_UNIT = 16
TILE_SPECS = {'slate': (1, 1), 'mottle': (1, 1), 'chipped': (1, 1),
              'cracked': (1, 1), 'wet': (1, 1), 'long-slate': (2, 1)}


def make_tiles():
    result = {}
    for index, (name, (length, width)) in enumerate(TILE_SPECS.items()):
        lu, wv = GROUND_UNIT*length, GROUND_UNIT*width
        yy, xx = np.mgrid[0:(lu+wv)//2, 0:lu+wv]
        # Sample pixel centres inside a half-open diamond, exactly as the production
        # card does for the lid of its standard box. Adjacent diamonds own every
        # pixel once. The near corner is the boundary (wv, height), outside the PNG.
        sx = xx + .5 - lu
        sy = yy + .5
        a, b = sy - sx*.5, sy + sx*.5
        visible = (a >= 0) & (a < lu) & (b >= 0) & (b < wv)
        aa, bb = a.astype(int), b.astype(int)
        rng = np.random.default_rng(3156 + index)
        relief = np.full(xx.shape, 127, dtype=np.uint8)
        grain = rng.choice((-3,-2,0,0,0,1,2,4), xx.shape).astype(np.float32)
        grain += 2*np.sin(.45*aa + .16*bb + index) + 2*np.sin(.51*bb + index)
        if name == 'mottle':
            grain += np.where((aa-7)**2 + (bb-10)**2 < 19, 6, 0)
        elif name == 'chipped':
            grain -= np.where((aa+2*bb < 13) | (lu-aa+bb < 5), 12, 0)
        elif name == 'cracked':
            grain -= np.where((aa<12) & (np.abs(bb - np.floor(4 + aa*.43 + np.sin(aa*.81))) < .7), 16, 0)
        elif name == 'wet':
            grain -= np.where((aa-11)**2/49 + (bb-9)**2/9 < 1, 8, 0)
        # Give each seam one owner. A one-pixel dark mortar line may receive a
        # narrow bevel on the edge facing the upper-left key light.
        mortar = (aa == 0) | (bb == 0)
        grain[mortar] -= 17
        relief[mortar] = 111
        bevel = (aa == 1) & (bb > 0)
        grain[bevel] += 6
        relief[bevel] = 138
        base = np.array([88,105,103]) + (index % 3 - 1)*3
        rgb = np.clip(base + grain[:,:,None], 0, 255).astype(np.uint8)
        rgba = np.dstack((rgb, visible.astype(np.uint8)*255))
        rgba[~visible] = 0
        result[name] = Image.fromarray(rgba), Image.fromarray(relief), a, b
    return result


def tile_manifest():
    assets = {}
    for name, (length, width) in TILE_SPECS.items():
        size = [(length + width)*16, (length + width)*8]
        assets[name] = {'file': name + '.png', 'size_px': size, 'footprint_tiles': [width,length],
                        'height_m': 0, 'height_px': 0, 'anchor_px': [width*16, size[1]]}
    return {'meters_per_tile': 1, 'ground_axis_x_px': [16,8], 'ground_axis_y_px': [-16,8],
            'height_px_per_meter': 20, 'anchor': 'Nearest ground corner, measured from the top-left image boundary.',
            'assets': assets}


def pavement(s, tiles, start, end, back, front, far=False):
    # Lay the same source diamonds that are delivered as transparent PNGs. Only
    # the cut stone against the end walls and curb falls short of a full metre.
    s.floor(start, back, end, front, '#354a4a', 116)
    grid_u = floor(start / GROUND_UNIT) * GROUND_UNIT
    grid_v = 172 + floor((back - 172) / GROUND_UNIT) * GROUND_UNIT
    singles = ('slate','slate','slate','mottle','chipped','wet','cracked','slate')
    for v in range(grid_v, front, GROUND_UNIT):
        u = grid_u
        while u < end:
            tile_id = ((u//16 + 537)*73856093) ^ (((v-172)//16 + 91)*19349663)
            # Paired slabs lie on the same one-metre grid as the single stones.
            name = 'long-slate' if (tile_id // 7) % 5 == 0 else singles[(tile_id // 13) % len(singles)]
            texture, height, along, across = tiles[name]
            span = TILE_SPECS[name][0] * GROUND_UNIT
            near_x, near_y = project(u, v + GROUND_UNIT)
            xy = (near_x - GROUND_UNIT, near_y - texture.height)
            alpha = texture.getchannel('A')
            if u < start or u+span > end or v < back or v+GROUND_UNIT > front:
                inside = (u+span-along >= start) & (u+span-along < end) & (v+across >= back) & (v+across < front)
                alpha = Image.fromarray(np.asarray(alpha)*inside)
            if far:
                dark = np.asarray(texture)[:,:,:3].astype(np.float32) * [.65,.69,.70]
                s.image.paste(Image.fromarray(dark.astype(np.uint8)), xy, alpha)
            else:
                s.image.paste(texture.convert('RGB'), xy, alpha)
            s.height.paste(height, xy, alpha)
            u += span


def painting_source():
    source = DEFAULT_OUT.parents[2] / 'design/pixel_2d/sources/station_plate.png'
    with Image.open(source) as plate:
        return np.asarray(plate.convert('RGB').resize((720,450),Image.Resampling.LANCZOS))


def damp_masonry(s, source):
    # Some older bays retain brick and ivy. Newer cast-concrete bays keep the
    # direction boards, conduits and louvres laid out by painted_walls().
    for i,u in enumerate(range(-490,3570,166)):
        if i%3==0:
            continue
        lx, bottom=project(u,FAR_WALL,0)
        rx, y=project(u+166,FAR_WALL,168)
        x0,x1=max(0,lx),min(CANVAS[0],rx)
        y0,y1=max(0,y),min(CANVAS[1],bottom+2)
        if x1<=x0 or y1<=y0:
            continue
        dx=np.arange(x0,x1,dtype=np.float32)[None,:]-lx
        z=bottom-dx*.5-np.arange(y0,y1,dtype=np.float32)[:,None]
        px=np.clip(np.rint(3+dx*.9),0,157).astype(int)
        py=157-.27*px-z*.97
        sample=source[np.clip(np.rint(py),0,449).astype(int),px]
        alpha=np.clip(z*.2,0,1)*np.clip(py/9,0,1)*np.clip(np.minimum(dx,166-dx)/7,0,1)*.86
        base=np.asarray(s.image.crop((x0,y0,x1,y1)),dtype=np.float32)
        rgb=base*(1-alpha[:,:,None])+sample*alpha[:,:,None]
        s.image.paste(Image.fromarray(np.clip(rgb,0,255).astype(np.uint8)),(x0,y0))


def sleeper_texture(s, source, center):
    # The flat rails, ties and damp sump all come from a plane underneath the
    # pictured train, rectified to the narrower gauge of the walkable station.
    for start in range(-550,3400,120):
        corners=[project(u,v,-24) for u in (start,start+120) for v in (center-46,center+46)]
        x0=max(0,min(p[0] for p in corners)-1); x1=min(CANVAS[0],max(p[0] for p in corners)+2)
        y0=max(0,min(p[1] for p in corners)-1); y1=min(CANVAS[1],max(p[1] for p in corners)+2)
        if x1<=x0 or y1<=y0:
            continue
        xx=np.arange(x0,x1,dtype=np.float32)[None,:]+X_ORIGIN-160
        yy=np.arange(y0,y1,dtype=np.float32)[:,None]+Y_ORIGIN-1020-24
        depth=yy+.5*xx
        u=xx-depth
        side=depth+172-center
        sx=12+.80*(u-start)+.60*(side+18)
        sy=250.3+.80*(side+18)-.41*sx
        sample=source[np.rint(sy).astype(int).clip(0,449),np.rint(sx).astype(int).clip(0,719)]
        alpha=(u>=start)*(u<start+120)*np.clip((45-abs(side))/11,0,1)*.73
        alpha *= np.clip((np.abs(np.abs(side)-18)-1.4)/2.3,0,1)
        base=np.asarray(s.image.crop((x0,y0,x1,y1)),dtype=np.float32)
        rgb=base*(1-alpha[:,:,None])+(sample*1.10+3)*alpha[:,:,None]
        s.image.paste(Image.fromarray(np.clip(rgb,0,255).astype(np.uint8)),(x0,y0))


def service_trench(s,rng):
    # Outside the island and under the east gallery lies the pump-room cable well.
    for u in range(-600,3450,68):
        for v in range(70,550,36):
            base=tint((38,52,54),rng.randint(-5,5))
            s.floor(u,v,u+68,v+36,base,122,-27)
            s.line([(u,v,-27),(u+68,v,-27)],tint(base,-6),112)
            s.line([(u,v,-27),(u,v+36,-27)],tint(base,-8),111)
            for _ in range(6):
                x,y=u+rng.randrange(64), v+rng.randrange(32)
                s.line([(x,y,-27),(x+rng.randrange(1,5),y,-27)],tint(base,5))
    for v in (132,138,183,382,391,416,421,474):
        s.floor(-650,v,3450,v+2,'#18292e',109,-26)
        s.line([(-650,v-.7,-26),(3450,v-.7,-26)],'#495955',137)
        for u in range(-595,3460,43):
            s.floor(u,v-1.5,u+2,v+3,'#54605b',146,-26)
    for u in range(-412,3200,171):
        s.floor(u,404,u+35,448,'#1b2b30',109,-26)
        for v in range(408,448,5):
            s.line([(u+3,v,-26),(u+33,v,-26)],'#435451',136)


def gallery_panel(s,rng,u,v,width,depth):
    s.floor(u,v,u+width,v+depth,'#283a3c',115)
    for x in range(u+2,u+width-1,3):
        s.line([(x,v+1),(x,v+depth-1)],'#556463',134)
    for y in range(v+2,v+depth-1,4):
        s.line([(u+1,y),(u+width-1,y)],'#415657',131)
    # The treads are held inside angle iron, with paired zinc bolt heads.
    s.line([(u,v+depth),(u,v),(u+width,v)],'#81908a',147)
    s.line([(u+width,v+1),(u+width,v+depth),(u+1,v+depth)],'#394849',118)
    for x in (u+1.5,u+width-2):
        s.floor(x,v+1,x+1,v+2,'#a1a79b',150)
        s.floor(x,v+depth-3,x+1,v+depth-2,'#777e71',144)
    for _ in range(3):
        xx,yy=u+rng.randrange(1,width-4),v+rng.randrange(2,depth-2)
        s.line([(xx,yy),(xx+rng.randrange(1,4),yy)],'#73664f')


def rail_runs():
    spans = []
    for left, right in ((1790,1848), (2014,2072)):
        spans.extend([((left,261),(left,330)), ((right,261),(right,330))])
    for a,b in ((1769,1789), (1849,2013), (2073,2097)):
        spans.append(((a,331),(b,331)))
    spans.extend([((1768,332),(1768,398)), ((1768,398),(2098,398)), ((2098,332),(2098,398))])
    return spans


def guard_post():
    image = Image.new('RGBA',(6,20))
    d = ImageDraw.Draw(image)
    d.polygon([(0,18),(2,16),(5,17),(5,18),(3,19),(1,19)], fill='#525b54')
    d.polygon([(1,2),(3,1),(4,2),(4,17),(2,18),(1,17)], fill='#34494b')
    d.line([(1,2),(1,16)],fill='#85918a')
    d.line([(2,6),(2,15)],fill='#566b68')
    d.line([(2,1),(4,2)],fill='#a5a68a')
    d.point((3,13),fill='#736454')
    return image, (3,20)


def guard_rod(along, length):
    # The centreline approaches the near anchor from one of the two grid axes.
    # The bottom of the transparent canvas still denotes the ground below the bar.
    dy = ceil(length/2)
    near_x = 1 if along else length+1
    far_x = near_x + length if along else near_x-length
    height = dy+18
    image = Image.new('RGBA',(length+3,height))
    d = ImageDraw.Draw(image)
    for z, light, shadow in ((7,'#667671','#34494b'),(16,'#94947b','#43514c')):
        d.line([(far_x,height-dy-z+1),(near_x,height-z+1)],fill=shadow,width=2)
        d.line([(far_x,height-dy-z),(near_x,height-z)],fill=light)
    return image, (near_x,height)


def export_rails(out_dir):
    """Split each long run into Y-sorted half-metre rods and separately sorted posts."""
    rail_dir = out_dir/'rails'
    rail_dir.mkdir(parents=True,exist_ok=True)
    sources = {'post':guard_post()}
    centers = {'post':set()}
    for (u0,v0),(u1,v1) in rail_runs():
        along = u0 != u1
        length = abs(u1-u0)+abs(v1-v0)
        # End posts are shared at corners; intermediate posts are 1.5 m apart.
        for d in [*range(0,length,24),length]:
            u,v = (u0+d,v0) if along else (u0,v0+d)
            centers['post'].add((u,v))
        advanced=0
        while advanced<length:
            span=min(8,length-advanced)
            name=('along' if along else 'across')+'-'+str(span)
            if name not in sources:
                sources[name]=guard_rod(along,span)
            # An along-rail's west endpoint is nearest; an across-rail's south end is nearest.
            uv=(u0+advanced,v0) if along else (u0,v0+advanced+span)
            centers.setdefault(name,set()).add(uv)
            advanced+=span
    atlas=Image.new('RGBA',(sum(im.width for im,_ in sources.values()),max(im.height for im,_ in sources.values())))
    cells={}
    x=0
    for name,(sprite,anchor) in sources.items():
        sprite.save(rail_dir/(name+'.png'))
        atlas.paste(sprite,(x,0))
        cells[name]={'file':name+'.png','rect':[x,0,*sprite.size],'size_px':list(sprite.size),
                     'anchor_px':list(anchor), 'height_px':16,'height_m':.8}
        if name=='post':
            cells[name]['footprint_tiles']=[.125,.125]
        else:
            span=int(name.split('-')[1])/16
            cells[name]['footprint_tiles']=[.0625,span] if name.startswith('along') else [span,.0625]
        x+=sprite.width
    atlas.save(rail_dir/'rails.png')
    manifest={'height_px_per_meter':20, 'anchor':'Nearest ground point, measured from top-left image boundary.',
              'assets':cells,'placements_uv':{name:sorted(points) for name,points in centers.items()}}
    (rail_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


def inspection_gallery(s,rng):
    for u in range(1771,2099,32):
        # The steel beams descend below the grated terrace toward the service pipes.
        s.wall(u,u+4,398,-25,-2,'#273b3f',116)
        s.line([(u,398,-24),(u,398,-2)],'#63706b',137)
        s.line([(u+4,397,-23),(min(2098,u+25),397,-3)],'#43544e',131,2)
    platform_fascia(s,rng,1768,2098,331,399,17)
    s.floor(1768,331,2098,399,'#596965',127)
    for u in range(1770,2093,27):
        for v in (333,354,375):
            gallery_panel(s,rng,u,v,min(26,2097-u),20)
    # Two separate bridges allow a loop and leave the track head visible between.
    for left,right in ((1790,1848),(2014,2072)):
        for x in (left+1,right-3):
            s.polygon([(x,256,-2),(x,337,-2),(x,337,-8),(x,256,-8)],'#343f3c',115)
        s.floor(left,251,right,340,'#485856',123)
        for v in range(253,340,11):
            for u in (left+2,left+29):
                gallery_panel(s,rng,u,v,26,min(10,339-v))
        s.floor(left,249,right,254,'#7c8172',131)
        s.floor(left,336,right,341,'#7a8174',133)
        for x in range(left+2,right-2,8):
            s.polygon([(x,249),(x+4,249),(x+7,253),(x+3,253)],'#bb9a5f',138)
            s.polygon([(x,337),(x+4,337),(x+6,340),(x+2,340)],'#b39862',135)
    # Inspection sump: inset brass cover and access wheel stay flush with the deck.
    s.floor(1891,354,1928,376,'#233b3f',113)
    s.floor(1893,356,1926,374,'#71867f',134)
    s.floor(1895,358,1924,372,'#49605c',125)
    for k in range(3):
        s.line([(1900,361+3*k),(1919,361+3*k)],'#304745',113)
    for u in (1772,1937,2093):
        s.wall(u-3,u+3,398,1,5,'#334241',118)
        s.wall(u-2,u+2,398,2,4,'#d7ac6a',139)
        s.line([(u-1,398,4),(u+2,398,4)],'#ffdc99',145)

def lay_painted_stone(s,color):
    """Borrow diffuse pools of colour from the station art, underneath native grid detail."""
    # Blur beyond the source picture's mortar width. Only low-frequency illumination
    # survives reprojection. All visible stone edges and normals come from make_tiles().
    soft = np.asarray(Image.fromarray(color).filter(ImageFilter.GaussianBlur(7)), dtype=np.float32)
    # (end, source length, origin, screen-space cross axis, direction, illumination)
    bays = [(560, 340,  46, 335, 1.30, .37, False, .72),
            (884, 246, 236, 253, 1.30, .35, True,  .64),
            (1240,305,  16, 348, 1.45, .39, False, .88),
            (1556,306, 100, 310, 1.23, .35, True,  .94),
            (1860,234, 210, 260, 1.22, .32, False, .55),
            (2244,290,  20, 352, 1.37, .38, True,  .80),
            (2600,273, 143, 290, 1.22, .33, False, .69)]
    begin=START
    for end, span, ox, oy, vx, vy, reverse, saturated in bays:
        corners=[project(u,v) for u in (begin,end) for v in (86,258)]
        x0,y0 = (min(p[i] for p in corners)-1 for i in (0,1))
        x1,y1 = (max(p[i] for p in corners)+2 for i in (0,1))
        xx = np.arange(x0,x1,dtype=np.float32)[None,:]+X_ORIGIN-160
        yy = np.arange(y0,y1,dtype=np.float32)[:,None]+Y_ORIGIN-1020
        depth=yy+.5*xx
        u=xx-depth
        t=depth+86
        along=(u-begin)*span/(end-begin)
        if reverse:
            along, t = span-along,172-t
        sx=np.clip(np.rint(ox+.89*along+vx*t).astype(int),0,719)
        sy=np.clip(np.rint(oy-.385*along+vy*t).astype(int),0,449)
        painted=soft[sy,sx]
        mean=painted@np.array([.22,.64,.14],dtype=np.float32)
        painted=mean[:,:,None]+(painted-mean[:,:,None])*saturated
        base=np.array(s.image.crop((x0,y0,x1,y1)))
        # Tactile curbs, drainage fittings and seams across the whole island are laid later.
        deck=(u>=begin)&(u<end)&(depth>=-85.2)&(depth<85.3)
        join=np.clip(1-np.minimum(u-begin,end-u)/42,0,1)**1.4
        neutral=np.array([82,96,93],dtype=np.float32)
        blend=base + (painted-neutral)*(.69*(1-join[:,:,None]))
        base[deck]=np.clip(blend[deck],0,255).astype(np.uint8)
        s.image.paste(Image.fromarray(base),(x0,y0))
        begin=end

def warning_strip(s, rng, a, end, v, far=False):
    shade=(139,117,67) if not far else (103,94,62)
    height=6 if far else 7.5
    s.floor(a,v-1,end,v+height+1,'#54594d',114)
    for x in range(a,end,15):
        hi=min(x+15,end)
        col=tint(shade,rng.randrange(-9,6))
        s.floor(x+.5,v,hi-.4,v+height,col,131)
        s.line([(x+1,v+.2),(hi-1,v+.2)],tint(col,18),143)
        if ((x-a)//15)%7 in (0,6):
            for y in (v+2,v+5):
                for u in range(x+2,hi-1,4):
                    s.floor(u,y,u+1.2,y+1.1,tint(col,-16),143)
                    s.line([(u-.2,y-.3),(u+1.0,y-.3)],tint(col,28),152)
        else:
            for y in (v+2,v+4.4,v+6.5):
                s.line([(x+2,y),(hi-2,y)],tint(col,-11),124)
                s.line([(x+2,y-.7),(hi-2,y-.7)],tint(col,18),145)
        if rng.randrange(7)==0:
            px = rng.uniform(x+2,hi-3)
            s.line([(px,v),(px+1,v+2),(px-1,v+4),(px+2,v+height)],'#645f4e',112)


def industrial_grate(s,rng,u,v,w=25,h=10):
    s.floor(u-.8,v-.8,u+w+1,v+h+1,'#304344',103)
    s.floor(u,v,u+w,v+h,'#80827a',132)
    s.floor(u+1.4,v+1.4,u+w-1.4,v+h-1.4,'#394849',116)
    for i in range(2,w-2,3):
        s.line([(u+i,v+2),(u+i,v+h-2)],'#63706a',142)
    for x in (u+.8,u+w-1):
        for y in (v+1,v+h-1):
            s.line([(x,y),(x+.4,y)],'#a1a697',146)


DIGITS={ '0':('111','101','101','101','111'), '1':('010','110','010','010','111'),
         '2':('111','001','111','100','111'), '3':('111','001','011','001','111'),
         '4':('101','101','111','001','001') }


def platform_mark(s,rng,u,v,number):
    col=(159,155,123)
    for i, char in enumerate(f'{number:02d}'):
        for row,line in enumerate(DIGITS[char]):
            for x,val in enumerate(line):
                if val=='1':
                    p, q = u+2.2*(4*i+x), v+row*1.25
                    s.floor(p,q,p+2.0,q+1.25,tint(col,rng.randint(-15,5)),128)
    s.polygon([(u+21,v+2.0),(u+28,v+2.0),(u+28,v+.4),(u+33,v+3.2),
               (u+28,v+6),(u+28,v+4.2),(u+21,v+4.2)],col,128)
    for _ in range(4):
        x,y=u+rng.randrange(33),v+rng.randrange(6)
        s.line([(x,y),(x+1,y)],'#78817a')


def damp_marks(s,rng):
    # Uneven darkening, quiet specular fragments and oxide rims under standing water.
    # Large interactive puddles and their animated reflections are drawn by the arena.
    for i in range(29):
        u,v=rng.randrange(17,2580),rng.choice([rng.randrange(100,110),rng.randrange(238,247)])
        w,d=rng.uniform(4,22),rng.uniform(1.4,6)
        outline=[]
        for j in range(20):
            theta=2*pi*j/20
            r=rng.uniform(.55,1.08)
            outline.append((u+w*r*cos(theta),v+d*r*sin(theta)))
        wet=rng.choice([(60,80,80),(66,86,82),(71,88,87),(71,87,82)])
        s.polygon(outline,wet,122)
        if i%3==0:
            s.line(outline[1:5],tint(wet,11),127)
            for _ in range(2):
                xx=u+rng.uniform(-w*.4,w*.4)
                yy=v+rng.uniform(-d*.3,d*.3)
                # Specular streaks cut horizontally across the projected pavement.
                x,y=project(xx,yy)
                s.paint.line((x,y,x+rng.randint(2,5),y),fill=tint(wet,14))
    for u in (46,494,805,1057,1532,1741,2115,2520):
        industrial_grate(s,rng,u,232,30,4)
    for u in (221,760,1224,1944):
        number=1 if u<600 else 2 if u<1120 else 3 if u<1860 else 4
        platform_mark(s,rng,u,223,number)
    for u in (684,870,1022):
        # Waiting lanes have only the old painted end corners, worn from footsteps.
        for x in (u,u+32):
            side=1 if x==u else -1
            s.line([(x,108),(x,120),(x+side*7,120)],'#9c9981',129)
    for u,v in ((1148,119),(1611,216),(1920,117),(2156,217),(2407,112)):
        industrial_grate(s,rng,u,v,34,14)
    for u in (2021,2290):
        for du in range(0,78,10):
            s.line([(u+du,139),(u+du+5,139)],'#a09571',130)


def add_patina(canvas):
    """Broad blue-green damp shadows interleaved with warm pools of old ceiling light."""
    rng = np.random.default_rng(60402)
    w,h = CANVAS
    def noise(cell):
        lattice = rng.integers(0,256,(ceil(h/cell)+1,ceil(w/cell)+1),dtype=np.uint8)
        return (np.asarray(Image.fromarray(lattice).resize(CANVAS,Image.Resampling.BILINEAR),dtype=np.float32)-127.5)/127.5
    variation=2.2*noise(4)+3.6*noise(17)+4.7*noise(65)
    pixel=rng.integers(-3,4,(h,w),dtype=np.int8)
    variation+=pixel
    xx=np.arange(w,dtype=np.float32)[None,:]+X_ORIGIN-160
    yy=np.arange(h,dtype=np.float32)[:,None]+Y_ORIGIN-1020
    depth=yy+.5*xx
    length=xx-depth
    deck=(depth>-96)&(depth<90)&(length>=0)&(length<=2600)
    # Low-frequency directional contrast makes a large run of bays legible at walking speed.
    warm=np.zeros((h,w),np.float32)
    cool=np.zeros_like(warm)
    for u,v,wu,wv in [(417,157,91,127),(817,129,112,84),(1431,139,84,97),(2240,156,92,113),(2528,114,56,65)]:
        warm+=np.exp(-(((length-u)/wu)**2+((depth-(v-172))/wv)**2)*1.3)
    for u,v in [(120,171),(654,207),(1093,212),(1780,177),(2054,194),(2444,205)]:
        cool+=np.exp(-(((length-u)/92)**2+((depth-(v-172))/85)**2))
    raw=np.asarray(canvas.image)
    image=np.empty_like(raw)
    for channel,(yellow,blue) in enumerate(((26,-4),(19,7),(6,9))):
        delta=variation+deck*(warm*yellow+cool*blue)
        image[:,:,channel]=np.clip(raw[:,:,channel].astype(np.float32)+delta,0,255).astype(np.uint8)
    return Image.fromarray(image)


def pack(image):
    atlas=Image.new(image.mode,(STRIPS*STRIP,BAND_HEIGHT))
    for i in range(STRIPS):
        x=X_ORIGIN+i*STRIP
        y=floor(1020-(x-160)*.5)-696-Y_ORIGIN
        atlas.paste(image.crop((i*STRIP,y,(i+1)*STRIP,y+BAND_HEIGHT)),(i*STRIP,0))
    return atlas


def puddle_atlas(pavement, manifest):
    """Each cell shares its pixel origin with the actual tile under the puddle."""
    width, height = manifest['cell_px']
    columns = manifest['columns']
    centers = manifest['centers_uv']
    atlas = Image.new('RGBA', (width * columns, height * ceil(len(centers) / columns)))
    for index, (u, v) in enumerate(centers):
        rng = np.random.default_rng(7091 + index)
        center_x, center_y = project(u,v)
        left, top = center_x - width // 2, center_y - height // 2
        stone = np.asarray(pavement.crop((left, top, left + width, top + height)), dtype=np.float32)
        yy, xx = np.mgrid[0:height, 0:width]
        dx, dy = xx - width // 2, yy - height // 2
        cross = dy + .5 * dx
        radius = rng.uniform(29, 39)
        depth = rng.uniform(9, 14)
        # Shallow depressions pool across adjacent joints and narrow into little tongues.
        levels = 1 - (dx / radius) ** 2 - ((cross - 2*np.sin(dx/10)) / depth) ** 2
        for sign in (-1, 1):
            lobe_x = sign * rng.uniform(.56, .87) * radius
            lobe_y = rng.uniform(-.45, .45) * depth
            lobe = .77 - ((dx-lobe_x)/rng.uniform(8, 14))**2 - ((cross-lobe_y)/rng.uniform(4, 8))**2
            levels = np.maximum(levels, lobe)
        noise = Image.fromarray(rng.integers(0, 256, (12, 20), dtype=np.uint8))
        noise = np.asarray(noise.resize((width,height), Image.Resampling.BILINEAR), dtype=np.float32)/255 - .5
        levels += .60 * noise + .09 * (rng.random((height,width)) - .5)
        mask = levels > 0
        alpha = np.where(mask, np.clip(128 + levels*320, 0, 255), 0)
        # Reflected overhead light and a shadow stripe break at the same irregular shoreline.
        # Keep the floor pigments and joints in place under the shallow clear water.
        offset = rng.uniform(-13, 13)
        wobble = 1.3*np.sin(yy*.51 + index) + .6*np.sin(yy*1.19)
        column = np.exp(-((dx - offset - wobble)/rng.uniform(3.5, 7.0))**2)
        gleam = np.exp(-((dx - offset - 6 - wobble)/3)**2) * (.63+.37*np.cos(yy*.69))
        # Deep pockets near the arriving train and signal hut reflect ironwork;
        # other bays retain shallow damp patches. The slate joints show through.
        depth_mix = (.43,.58,.25,.32,.24,.31,.60,.23,.34,.24,.39,.29)[index]
        cold = np.array([25,46,50], dtype=np.float32)
        wet = stone * (1-depth_mix) + cold * depth_mix
        wet -= (column * (7+depth_mix*14))[:,:,None]
        bright_column = column * (.3+.7*np.maximum(0,np.cos(yy*.48+index)))
        wet += (gleam + .18*bright_column)[:,:,None] * np.array([16,35,39]) * (.40+depth_mix)
        if depth_mix > .40:
            narrow = np.exp(-((dx-offset-6-wobble)/1.15)**2)
            reflection_rows = (np.sin(yy*.72 + index) + np.sin(yy*.21) > .25)
            wet += (narrow*reflection_rows)[:,:,None] * np.array([16,28,30])
        wet += noise[:,:,None] * 3
        # Discrete cold half-lit edges occur only along a fraction of the water line.
        rim = (levels > 0) & (levels < .11) & (cross > 0) & (noise > .02)
        wet[rim] += np.array([4, 9, 9])
        rgba = np.dstack((np.clip(wet,0,255).astype(np.uint8), alpha.astype(np.uint8)))
        rgba[~mask] = 0
        atlas.paste(Image.fromarray(rgba), (width * (index % columns), height * (index // columns)))
    return atlas


def build(tiles):
    s=Surface()
    rng=Random(20611)
    source=painting_source()
    painted_walls(s,rng)
    damp_masonry(s,source)
    service_trench(s,rng)
    # Draw in depth order: far platform, two excavated rail beds, then the island lip.
    pavement(s,tiles,-600,3360,FAR_WALL,-10,True)
    warning_strip(s,rng,-600,3360,-20,True)
    platform_fascia(s,rng,-600,3360,FAR_WALL,-10,22)
    rail_bed(s,rng,32,False)
    rail_bed(s,rng,307,True)
    sleeper_texture(s,source,32)
    sleeper_texture(s,source,307)
    platform_fascia(s,rng,START,END,86,258,24)
    pavement(s,tiles,START,END,86,258)
    lay_painted_stone(s,source)
    for v in (93,244):
        warning_strip(s,rng,START,END,v)
    damp_marks(s,rng)
    inspection_gallery(s,rng)
    painted = add_patina(s)
    manifest = json.loads((DEFAULT_OUT / "station/puddles.json").read_text())
    return pack(painted), pack(normal_map(s.height,True)), puddle_atlas(painted, manifest)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT/'station')
    args=parser.parse_args()
    args.out_dir.mkdir(parents=True,exist_ok=True)
    export_rails(args.out_dir)
    tiles = make_tiles()
    tile_dir = args.out_dir / 'tiles'
    tile_dir.mkdir(parents=True,exist_ok=True)
    for name,(texture,_,_,_) in tiles.items():
        texture.save(tile_dir / (name + '.png'))
    (tile_dir / 'manifest.json').write_text(json.dumps(tile_manifest(), indent=2) + '\n')
    for name,im in zip(('platform.png','platform_n.png','puddles.png'),build(tiles)):
        im.save(args.out_dir/name)


if __name__=='__main__':
    main()

#!/usr/bin/env python3
"""Bake Station Zero's oblique architecture in the same pixel space as its floor."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from build_b2_pixel_assets import normal_map
from station_art import SOURCES

OUT = Path(__file__).resolve().parents[2] / "godot/assets/pixel_2d/station"
ORIGIN = (220, 232)
METAL = ("#657b79", "#394e50", "#28393c")
IRON = ("#62645b", "#434944", "#303734")
TEAL = ("#839690", "#546e6c", "#344c50")


def rgb(color):
    return tuple(bytes.fromhex(color[1:]))


def screen(u, v, z):
    return round(ORIGIN[0] + u + v), round(ORIGIN[1] + (v - u) * .5 - z)


def cast_to_floor(u, v, z):
    # Subtle upper-left key, with a shorter ground cast than the original camera projection.
    x,y=screen(u,v,0)
    return round(x+.22*z), round(y+.14*z)


def sample_face(image, corner, right, down, projection):
    """Sample texel centres in a projected parallelogram; edge-on surfaces cover no area."""
    p=np.array(projection(*corner))
    pu=np.array(projection(*right))-p
    pv=np.array(projection(*down))-p
    basis=np.array([pu,pv]).T
    if abs(np.linalg.det(basis))<.01:
        return None
    xmin,ymin=np.min([p,p+pu,p+pv,p+pu+pv],axis=0)
    xmax,ymax=np.max([p,p+pu,p+pv,p+pu+pv],axis=0)
    yy,xx=np.mgrid[ymin:ymax+1,xmin:xmax+1]
    du,dv=np.linalg.solve(basis,np.array([xx.ravel()+.5-p[0],yy.ravel()+.5-p[1]]))
    valid=(du>=0)&(dv>=0)&(du<1)&(dv<1)
    pixels=np.asarray(image.convert("RGBA"))
    out=np.zeros((du.size,4),dtype="uint8")
    out[valid]=pixels[(dv[valid]*image.height).astype(int),(du[valid]*image.width).astype(int)]
    return out.reshape(yy.shape+(4,)), (int(xmin),int(ymin))


class Sprite:
    def __init__(self):
        self.image = Image.new("RGBA", (680, 350))
        self.glow = Image.new("RGBA", self.image.size)
        self.cast = Image.new("RGBA", self.image.size)
        self.contact = Image.new("L", self.image.size)

    def polygon(self, points, color, edge=None):
        ImageDraw.Draw(self.image).polygon([screen(*p) for p in points], fill=color, outline=edge)
        ImageDraw.Draw(self.cast).polygon([cast_to_floor(*p) for p in points],fill="white")

    def line(self, points, color, width=1, glow=False):
        xy = [screen(*p) for p in points]
        ImageDraw.Draw(self.image).line(xy, fill=color, width=width)
        if glow:
            ImageDraw.Draw(self.glow).line(xy, fill=color, width=width)
        else:
            ImageDraw.Draw(self.cast).line([cast_to_floor(*p) for p in points],fill="white",width=width)

    def dot(self, p, color, glow=False):
        self.line([p, p], color, glow=glow)

    def skin(self, image, corner, right, down, glow=False):
        sample=sample_face(image,corner,right,down,screen)
        if sample:
            pixels,offset=sample
            if not glow:
                roof=corner[2]==right[2]==down[2]
                light=1.17 if roof else (1.02 if corner[0]==right[0] else .82)
                pixels[:,:,:3]=np.clip(pixels[:,:,:3].astype(float)*light,0,255).astype("uint8")
            target=self.glow if glow else self.image
            target.alpha_composite(Image.fromarray(pixels),offset)
        if not glow:
            shadow=sample_face(image,corner,right,down,cast_to_floor)
            if shadow:
                pixels,offset=shadow
                self.cast.alpha_composite(Image.fromarray(pixels),offset)

    def contact_patch(self,u,v,w,d):
        corners=[(u,v,0),(u+w,v,0),(u+w,v+d,0),(u,v+d,0)]
        ImageDraw.Draw(self.contact).polygon([screen(*point) for point in corners],fill=255)

    def box(self, u, v, z, w, d, h, colors, rim=None):
        top, right, left = colors
        if z==0:
            self.contact_patch(u,v,w,d)
        ew, ed, ez = u+w, v+d, z+h
        solid = lambda c: Image.new("RGBA",(1,1),c)
        self.skin(solid(left),(u,v,ez),(u,ed,ez),(u,v,z))
        self.skin(solid(right),(u,ed,ez),(ew,ed,ez),(u,ed,z))
        self.skin(solid(top),(u,v,ez),(ew,v,ez),(u,ed,ez))
        if rim:
            # Inset by one texel. Exposed edges retain the pixel-centre silhouette.
            self.line([(u+1,v+1,ez),(u+1,ed-1,ez),(ew-1,ed-1,ez)],rim)


def plate(w, h, base, seed, grain=5):
    rng = np.random.default_rng(seed)
    def cloud(scale):
        grid = rng.integers(0, 255, (max(2, h//scale), max(2, w//scale)), dtype="uint8")
        enlarged = Image.fromarray(grid).resize((w,h), Image.Resampling.BILINEAR)
        return (np.asarray(enlarged).astype(float)-128)/52
    delta = cloud(14)*grain + cloud(4)*grain*.48 + rng.normal(0, grain*.32, (h,w))
    arr = np.clip(np.array(rgb(base))+np.round(delta)[:,:,None], 0, 255).astype("uint8")
    return Image.fromarray(arr).convert("RGBA")


@lru_cache(maxsize=6)
def drawing(code):
    library = SOURCES.parents[1] / "b2_platform_assets" / "turnarounds"
    path = next(library.glob(code + "_*.png"))
    return Image.open(path).convert("RGB").resize((800,450),Image.Resampling.LANCZOS)


def surface(code, box, size, tint=(1.02,1.06,1.01), lift=5):
    patch=drawing(code).crop(box)
    patch=patch.resize(size,Image.Resampling.LANCZOS).filter(ImageFilter.UnsharpMask(.65,90,2))
    return Image.fromarray(np.clip(np.asarray(patch)*tint+lift,0,255).astype("uint8")).convert("RGBA")


def clock():
    a=Sprite()
    a.box(-6,-5,0,12,10,5,IRON,"#939385")
    post=surface("C10",(165,125,182,396),(7,57),(.91,.94,.85),4)
    textured_box(a,-2,-2,4,4,4,57,post,post,post)
    for z in (4,10,49,55):
        a.box(-4,-2,z,8,5,2,IRON,"#a09b83")
    # The vertical dial is squared up first, then fixed to the station-facing plane.
    dial=surface("C09",(103,86,167,149),(30,30),(.40,.34,.22),102)
    yy,xx=np.indices((30,30))
    r=np.hypot(xx-14.5,yy-14.5)
    pix=np.array(dial)
    inside=np.clip(4.-np.maximum(0,r-6)*2.3,-18,4)[:,:,None]
    pix[:,:,:3]=np.clip(pix[:,:,:3].astype(float)+inside,0,255)
    pix[:,:,3]=np.where(r<14.5,255,0)
    dial=Image.fromarray(pix)
    d=ImageDraw.Draw(dial)
    d.ellipse((1,1,28,28),outline="#817758",width=2)
    d.arc((2,2,27,27),189,278,fill="#e2d0a3")
    for i in range(60):
        angle=i*math.pi/30
        if i%5==0:
            d.line([(15+round(9*math.sin(angle)),15-round(9*math.cos(angle))),
                    (15+round(11*math.sin(angle)),15-round(11*math.cos(angle)))],fill="#524c3e")
        elif i%2==0:
            d.point((15+round(11*math.sin(angle)),15-round(11*math.cos(angle))),fill="#85806a")
    d.line([(9,12),(15,15),(18,6)],fill="#3e3f34",width=2)
    d.point((15,15),fill="#985c3b")
    shell=Image.new("RGBA",dial.size)
    ImageDraw.Draw(shell).ellipse((0,0,29,29),fill="#4c5149",outline="#98907a")
    for v in range(-3,4):
        a.skin(shell,(-15,v,83),(15,v,83),(-15,v,53))
    a.skin(dial,(-15,4,83),(15,4,83),(-15,4,53))
    return a


def cabin():
    a=Sprite()
    a.box(-48,-16,0,96,32,60,("#7e8781","#75837b","#506966"))
    front=Image.new("RGBA",(107,60))
    # One extra glazed bay extends the kiosk into an occupied signal cabin.
    front.paste(surface("C11",(66,100,148,369),(26,60)),(0,0))
    front.paste(surface("C11",(66,100,280,369),(81,60)),(26,0))
    data=np.array(front)
    yy,xx=np.indices((60,107))
    glass=(yy>4)&(yy<27)&(data[:,:,0]>43)
    interior=np.where(xx<56,1.,.60)
    glow=(1-(yy-4)/40).clip(.25,1)*interior
    data[:,:,:3]=np.clip(data[:,:,:3].astype(float)+glass[:,:,None]*glow[:,:,None]*np.array([89,61,20]),0,255).astype("uint8")
    front=Image.fromarray(data)
    light=np.zeros_like(data)
    light[glass]=data[glass]
    light[:,:,3]=np.where(glass,78,0)
    a.skin(front,(-48,16,60),(48,16,60),(-48,16,0))
    a.skin(Image.fromarray(light),(-48,16,60),(48,16,60),(-48,16,0),True)
    # A standard 1 m x 2 m access door beside the lit relay window.
    door=surface("C11",(147,98,211,369),(16,40))
    a.skin(door,(27,16,40),(43,16,40),(27,16,0))
    a.line([(27,16,40),(43,16,40)],"#aaa58d")
    a.line([(39,16,17),(41,16,17)],"#ccb693")
    window=surface("C11",(76,107,143,228),(19,24),(.99,.89,.70),19)
    a.skin(window,(-43,16,56),(-24,16,56),(-43,16,32))
    side=surface("C11",(371,99,489,369),(29,60),(.85,.95,.89),3)
    a.skin(side,(-48,-16,60),(-48,16,60),(-48,-16,0))
    a.box(-52,-18,60,104,36,6,("#75807a","#3e4b47","#34423f"),"#929888")
    # Reproject the actual surrounding seam, access panel and handrail from the kiosk roof.
    roof=drawing("C11").transform((114,33),Image.Transform.QUAD,
        (551,127,651,151,746,132,636,105),resample=Image.Resampling.BICUBIC)
    a.skin(roof,(-52,-18,66),(52,-18,66),(-52,18,66))
    metal=surface("C11",(56,83,318,101),(115,5))
    a.skin(metal,(-52,18,66),(52,18,66),(-52,18,60))
    a.box(-44,-3,67,19,11,10,METAL,"#8f9c8e")
    for i in range(-41,-26,3):
        a.line([(i,-1,78),(i,6,78)],"#3e514f")
    # Galvanised flashing, gutter return, fan blades and wiring on the side wall.
    a.line([(-52,17,62),(-52,18,56),(-48,18,53),(-48,18,7),(-45,19,4)],"#344c48",3)
    a.line([(-52,17,62),(-51,18,56),(-47,18,52),(-47,18,7)],"#948d76")
    for z in (12,28,43):
        a.line([(-50,17,z),(-45,17,z)],"#9d977d",2)
    a.box(20,-13,67,22,8,4,("#869389","#526960","#4c5c55"),"#aaa891")
    for u in range(23,40,3):
        a.line([(u,-11,72),(u,-7,72)],"#425a52")
    for u in (-48,-32,-16,0,16,32,49):
        a.dot((u,18,65),"#c1b59a")
        a.line([(u,16,61),(u,16,57)],"#876a51")
    for u in (-42,-14,12):
        a.line([(u,17,4),(u+2,17,8),(u+5,17,8),(u+4,17,6)],"#8d7258")
    # Amber-framed signal diagram above the cabin.
    a.box(-35,7,67,2,3,8,IRON)
    a.box(21,7,67,2,3,8,IRON)
    board=plate(72,18,"#283d3e",826,2); eb=Image.new("RGBA",board.size)
    d,e=ImageDraw.Draw(board),ImageDraw.Draw(eb)
    d.rectangle((0,0,71,17),outline="#ab9a78")
    d.text((3,2),"S4",font=ImageFont.load_default(size=12),fill="#f1c680")
    for col,row,n in ((21,5,5),(21,10,9),(33,5,5),(43,5,7),(54,9,5)):
        d.line((col,row,col+n,row),fill="#86a594")
    d.line([(26,5),(31,10),(39,10),(44,5),(49,5),(53,9),(65,9)],fill="#efbd6b")
    e.line([(26,5),(31,10),(39,10),(44,5),(49,5),(53,9),(65,9)],fill=(212,159,77,190))
    a.skin(board,(-42,8,90),(30,8,90),(-42,8,72))
    a.skin(eb,(-42,8,90),(30,8,90),(-42,8,72),True)
    return a


def board():
    a=Sprite()
    for x in (-25,22):
        a.box(x,-2,0,3,4,59,IRON,"#929888")
        a.box(x-2,-3,0,6,6,3,IRON)
    a.box(-29,-3,23,58,6,37,("#777c6c","#5c6456","#485747"),"#aaab93")
    f=surface("C09",(65,49,278,301),(55,40),(.98,1.0,.92),5)
    a.skin(f,(-27,4,60),(27,4,60),(-27,4,20))
    a.line([(-25,4,58),(24,4,58)],"#d9c597")
    return a


def relay():
    a=Sprite()
    a.box(-15,-6,0,30,12,36,("#8a988a","#798779","#566f65"),"#abb29c")
    a.box(-16,-7,0,32,14,2,IRON)
    a.box(-16,-7,35,32,14,3,("#8a998e","#5c726b","#4a625d"),"#a2ac9a")
    front=surface("C10",(31,175,123,398),(29,36),(1.,1.,.94),6)
    original=np.asarray(front)[:,:,:3].astype(float)
    tone=original.mean(2)
    # Reuse the lock plate, split leaves and battered hinges in green service enamel.
    new=np.clip(np.stack((tone*.86+7,tone*1.03+13,tone*.94+10),axis=-1),0,255).astype("uint8")
    front=Image.fromarray(new).convert("RGBA")
    d=ImageDraw.Draw(front)
    d.polygon([(13,22),(17,29),(9,29)],fill="#c2a069",outline="#746348")
    d.line([(14,24),(12,26),(14,26),(12,28)],fill="#474d40")
    a.skin(front,(-15,7,36),(15,7,36),(-15,7,1))
    a.skin(surface("C01",(383,41,435,98),(32,11)),(-16,-6,38),(16,-6,38),(-16,6,38))
    a.skin(surface("C10",(274,176,301,396),(12,36),(.73,.8,.75),3),
           (-15,-6,36),(-15,6,36),(-15,-6,1))
    return a


def pump():
    a=Sprite()
    a.box(-40,-12,0,80,24,5,("#8a9789","#5a6a61","#718277"),"#9b9f8c")
    iron=surface("C10",(161,142,184,310),(30,21),(.91,1.03,.93),11)
    # Cast pipe runs in U. Its cross-section is physically round in V and vertical height.
    for start,end,radius in ((-30,-24,13),(-24,-11,10),(-11,-6,13),(-6,11,10),(11,16,13)):
        for j in range(24):
            t1=2*math.pi*j/24
            t2=2*math.pi*(j+1)/24
            center=(t1+t2)*.5
            if math.cos(center)<-.01:
                continue
            v1,v2=radius*.78*math.cos(t1),radius*.78*math.cos(t2)
            z1,z2=19+radius*math.sin(t1),19+radius*math.sin(t2)
            light=round(66+35*math.sin(center)+5*math.cos(center))
            color=(max(28,light-7),max(32,light+5),max(29,light))
            a.polygon([(start,v1,z1),(end,v1,z1),(end,v2,z2),(start,v2,z2)],color)
    endplate=Image.new("RGBA",(22,26))
    d=ImageDraw.Draw(endplate)
    d.ellipse((0,0,21,25),fill="#57665d",outline="#9c9f8a",width=2)
    d.ellipse((5,5,16,20),fill="#344a44",outline="#758779",width=2)
    for dx,dy in ((11,3),(3,11),(18,12),(11,22)):
        d.point((dx,dy),fill="#d0baa0")
    a.skin(endplate,(-30,-10,32),(-30,11,32),(-30,-10,6))
    textured_box(a,12,-9,5,22,18,24,iron,iron,iron)
    for u in range(15,33,4):
        a.line([(u,9,7),(u,9,27)],"#374d45")
    a.box(-7,-5,26,13,10,4,IRON)
    a.box(-2,-2,30,4,4,12,METAL)
    wheel=Image.new("RGBA",(19,19))
    d=ImageDraw.Draw(wheel)
    d.ellipse((0,0,18,18),outline="#603f34",width=3)
    d.ellipse((1,1,17,17),outline="#ba7958")
    d.line((2,9,16,9),fill="#9c5943",width=2)
    d.line((9,2,9,16),fill="#9c5943",width=2)
    a.skin(wheel,(-9,-9,43),(10,-9,43),(-9,10,43))
    gauge=surface("C10",(132,126,149,143),(9,9),(1,.97,.80),4)
    a.skin(gauge,(11,10,34),(20,10,34),(11,10,25))
    return a


def service_underpass():
    """Rear of the exit stairwell. Its eastern roof steps down towards the buffer stop."""
    a = Sprite()
    wall = surface("C11", (66, 212, 145, 355), (32, 52), (.75, .87, .86), 5)
    roof = plate(64, 24, "#586b68", 1244, 5)
    panels = ((-80, 96, 77), (16, 32, 57), (48, 32, 34))
    for u, width, height in reversed(panels):
        a.box(u, -12, 0, width, 24, height, METAL)
        a.skin(wall, (u, -12, height), (u, 12, height), (u, -12, 0))
        a.skin(wall, (u, 12, height), (u+width, 12, height), (u, 12, 0))
        a.skin(roof, (u, -12, height), (u+width, -12, height), (u, 12, height))
        for seam in range(u+4, u+width, 16):
            a.line([(seam, -11, height), (seam, 11, height)], "#83938b")
            a.line([(seam+1, -11, height), (seam+1, 11, height)], "#425655")
        a.line([(u, -12, height), (u, 12, height), (u+width-1, 12, height)], "#88968c")
        a.line([(u, -11, 2), (u, 12, 2), (u+width-1, 12, 2)], "#283b3d", 2)
        if u > 0:
            a.box(u+4, 12, height-22, 21, 1, 14, IRON)
            for z in range(height-20, height-9, 3):
                a.line([(u+6, 13, z), (u+23, 13, z)], "#89948a")
    return a


def shutter():
    a=Sprite()
    a.box(-45,-9,0,90,17,76,TEAL)
    f=surface("C01",(46,39,326,380),(90,77),(.98,1.07,1.02),4)
    # Through the broken leaf, a locked services grille and risers remain visible.
    pipe=surface("C10",(126,169,204,398),(16,30),(.53,.65,.62),0)
    f.paste(pipe,(56,33))
    d=ImageDraw.Draw(f)
    d.rectangle((28,3,57,13),fill="#343831",outline="#969079")
    d.text((31,2),"M04",font=ImageFont.load_default(size=10),fill="#dfc58d")
    a.skin(f,(-45,9,77),(45,9,77),(-45,9,0))
    flank=surface("C01",(382,45,435,377),(22,77),(.82,.89,.86),3)
    a.skin(flank,(-45,-9,77),(-45,9,77),(-45,-9,0))
    for u in (-48,42):
        a.box(u,-10,0,6,20,80,IRON)
        frame=surface("C01",(45,43,70,378),(6,80))
        a.skin(frame,(u,10,80),(u+6,10,80),(u,10,0))
        a.skin(flank,(u,-10,80),(u,10,80),(u,-10,0))
    a.box(-50,-12,78,101,23,5,IRON,"#8e917e")
    roof=surface("C01",(499,33,744,89),(101,23),(1,1.04,.98),3)
    a.skin(roof,(-50,-12,83),(51,-12,83),(-50,11,83))
    a.skin(surface("C01",(46,37,326,49),(101,5)),(-50,11,83),(51,11,83),(-50,11,78))
    # The unstaffed bay has a drive motor, a dangling cable and an intercom.
    a.box(-42,0,83,25,9,8,("#8c9281","#5b6c62","#3b514a"),"#aea489")
    for u in range(-40,-17,3):
        a.line([(u,2,92),(u,7,92)],"#435850")
    a.line([(-49,9,75),(-52,9,66),(-52,9,49),(-49,9,44)],"#333e39",2)
    a.box(-48,9,30,8,3,13,("#787a69","#77795e","#526056"),"#b1a58b")
    for z in (39,40,41):
        a.line([(-46,13,z),(-42,13,z)],"#3e4c43")
    a.dot((-44,13,34),"#efa35d",True)
    for u in (-47,45):
        for z in (8,19,32,46,60,74):
            a.dot((u,12,z),"#a5a18a")
            a.dot((u+1,12,z-1),"#453f35")
        a.line([(u,12,55),(u,12,47),(u+1,12,45)],"#795e47")
        a.line([(u+2,12,19),(u+1,12,11)],"#926f52")
    for u in (-32,20):
        a.line([(u,11,73),(u+12,11,73)],"#ffc383",2,True)
    return a


def signal():
    a=Sprite()
    a.box(-5,-3,0,10,7,4,IRON)
    a.box(-2,-1,3,4,3,38,IRON,"#879085")
    x,y=screen(0,0,48)
    dr=ImageDraw.Draw(a.image)
    dr.rounded_rectangle((x-5,y-11,x+5,y+9),radius=4,fill="#293b38",outline="#788777")
    for pos,col in ((-5,"#e37855"),(2,"#485c50")):
        dr.ellipse((x-2,y+pos-2,x+2,y+pos+2),fill=col,outline="#575a47")
    ImageDraw.Draw(a.glow).ellipse((x-1,y-6,x+1,y-4),fill="#ff9268")
    return a


def textured_box(sprite, u, v, z, w, depth, height, top, left, right):
    if z==0:
        sprite.contact_patch(u,v,w,depth)
    up, vp, zp = u+w, v+depth, z+height
    sprite.skin(left,(u,v,zp),(u,vp,zp),(u,v,z))
    sprite.skin(right,(u,vp,zp),(up,vp,zp),(u,vp,z))
    sprite.skin(top,(u,v,zp),(up,v,zp),(u,vp,zp))


def placed_surface(src, corners, size):
    return src.transform(size, Image.Transform.QUAD, corners, resample=Image.Resampling.BICUBIC).convert("RGBA")


def painted_column(height):
    a=Sprite()
    cap=surface("C02",(407,81,519,188),(16,16),(.98,1.03,.95),8)
    east=surface("C02",(78,99,180,359),(14,height-11),(.98,1.08,1.03),16)
    west=surface("C02",(256,99,355,359),(14,height-11),(.99,1.08,1.03),12)
    trim=surface("C02",(66,364,191,395),(16,6),(.98,1.04,.98),8)
    textured_box(a,-8,-8,0,16,16,6,cap,trim,trim)
    textured_box(a,-7,-7,6,14,14,height-11,cap,west,east)
    cornice=surface("C02",(65,80,195,97),(16,5),(.94,1.03,.98))
    textured_box(a,-8,-8,height-5,16,16,5,cap,cornice,cornice)
    return a


def gantry():
    a=Sprite()
    # The gantry's local U=0 is midspan. Posts centre 7 cells apart.
    a.box(-60,-3,84,120,6,5,("#756755","#5a5144","#5a5347"),"#a29678")
    for u in (-50,47):
        a.box(u,-1,71,3,3,14,IRON)
        a.box(u-1,-2,81,5,5,3,METAL)
    a.box(-52,-2,51,104,4,22,("#8e7a5c","#524b3c","#685943"),"#a59b80")
    src=Image.open(SOURCES/"station_objects.png").crop((1024,0,1536,512))
    panel=placed_surface(src,(85,293,85,393,430,465,430,357),(102,20))
    a.skin(panel,(-51,2,72),(51,2,72),(-51,2,52))
    vals=np.array(panel)
    r,g,b,alpha=vals.astype(int).transpose(2,0,1)
    vals[(r<161)|(g-b<23)|(r-b<65)|(alpha<175)]=0
    a.skin(Image.fromarray(vals),(-51,2,72),(51,2,72),(-51,2,52),True)
    return a


def station_bench():
    a=Sprite()
    metal=surface("C04",(53,47,136,91),(16,13),(.95,1.03,.99),18)
    for u in (-21,0,19):
        a.box(u,-5,0,4,10,2,METAL,"#93978a")
        a.box(u+1,-2,2,2,5,7,IRON)
    a.box(-24,-5,8,48,11,3,IRON,"#929184")
    chair=surface("C04",(42,40,316,104),(48,12),(.98,1.08,1.02),16)
    a.skin(chair,(-24,-5,21),(24,-5,21),(-24,-4,10))
    a.line([(-24,-6,21),(24,-6,21)],"#a4a797")
    a.skin(metal,(-24,-4,11),(24,-4,11),(-24,6,11))
    for u in (-23,-8,8,23):
        a.line([(u,5,10),(u,5,14),(u,3,15),(u,-4,15),(u,-5,13)],"#3f4c49",2)
        a.line([(u,4,14),(u,3,15),(u,-3,15)],"#a9a99a")
    return a


def baggage():
    a=Sprite()
    original=Image.open(SOURCES/"station_objects.png").crop((1024,512,1536,1024))
    top=placed_surface(original,(173,297,103,330,223,360,333,315),(20,11))
    front=placed_surface(original,(224,361,225,451,420,377,417,313),(18,12))
    flank=placed_surface(original,(100,331,101,408,221,450,220,362),(10,12))
    textured_box(a,-10,-6,0,20,12,11,top,flank,front)
    textured_box(a,-7,-4,11,14,9,6,top,flank,front)
    a.line([(-2,0,17),(-2,0,19),(2,0,19),(2,0,17)],"#585342")
    return a


def standard_crate():
    a=Sprite()
    # Same proportions as the production card, with planks and hinges on their physical faces.
    def wood(color,seed):
        mat=plate(16,16,color,seed,7)
        d=ImageDraw.Draw(mat)
        for j in (4,9,14):
            d.line((0,j,15,j),fill="#534638")
            d.line((1,j+1,14,j+1),fill="#a58c66")
        for k in (2,12):
            d.rectangle((k,0,k+1,15),fill="#646b60")
            for j in (2,12):
                d.point((k,j),fill="#c3b896")
        return mat
    top=wood("#ae956e",32)
    left=wood("#927955",43)
    right=wood("#826a50",54)
    d=ImageDraw.Draw(left)
    d.line((6,7,10,7),fill="#352f28",width=2)
    textured_box(a,-8,-8,0,16,16,16,top,left,right)
    return a


def illuminated_post():
    a=Sprite()
    a.box(-4,-4,0,8,8,3,IRON)
    a.box(-3,-3,3,6,6,7,IRON,"#89907c")
    cast=surface("C10",(166,127,183,389),(4,63),(.95,.96,.81),10)
    textured_box(a,-2,-2,10,4,4,60,cast,cast,cast)
    for z in (11,19,44,66):
        a.box(-3,-3,z,6,6,2,IRON,"#948d78")
    a.box(-2,-2,70,17,3,3,IRON,"#938a72")
    a.line([(0,0,62),(10,0,69),(13,0,71)],"#635f50",2)
    a.box(10,-2,58,6,5,3,IRON)
    a.box(10,-2,61,6,5,8,("#e4b978","#dbae65","#efc580"))
    a.box(9,-3,69,8,7,3,IRON,"#9b8c71")
    for u in (10,15):
        a.line([(u,3,60),(u,3,68)],"#725637")
    a.line([(12,3,63),(12,3,68)],"#ffd88c",2,True)
    return a


def extinguisher():
    a=Sprite()
    # A circular tank has no privileged horizontal axis. Mount it on a squared, projected base.
    a.box(-2,-2,0,4,4,2,IRON)
    shell=surface("C10",(32,178,119,395),(7,17),(1.2,.84,.73),16)
    x,y=screen(0,0,0)
    d=ImageDraw.Draw(a.image)
    d.rounded_rectangle((x-3,y-17,x+3,y-2),radius=2,fill="#77483a",outline="#524036")
    a.image.alpha_composite(shell.crop((0,0,5,12)),(x-2,y-15))
    d.line((x-2,y-13,x-2,y-5),fill="#b66b4f")
    d.rectangle((x-1,y-11,x+2,y-8),fill="#c9b594")
    d.line([(x-2,y-17),(x-1,y-19),(x+2,y-20)],fill="#a79871",width=2)
    d.line([(x+1,y-16),(x+4,y-14),(x+5,y-7)],fill="#39453c")
    return a


def rolling_stock(driver):
    a=Sprite()
    # 10 m saloon, 2.5 m gauge envelope; tread is sunk only into the already excavated railbed.
    metal=surface("C06",(492,41,534,62),(12,12),(.91,1.12,1.06),5)
    wheel=surface("C06",(452,176,627,219),(36,9),(.91,1.02,.99),2)
    for u in (-62,28):
        textured_box(a,u,-14,0,35,30,10,metal,wheel,wheel)
    under=surface("C06",(448,170,764,185),(152,10),(.85,.95,.92),4)
    textured_box(a,-77,-18,6,154,36,10,metal,under,under)

    side=surface("C06",(443,42,797,166),(160,47),(.73,.98,.91),10)
    # Lamp and carriage window channels from the painted station plate, rectified as flat enamel.
    src=Image.open(SOURCES/"station_plate.png").resize((720,450),Image.Resampling.LANCZOS)
    painted=placed_surface(src,(218,88,218,163,403,98,403,24),(154,46))
    side=Image.blend(side,painted.resize(side.size),.88)
    nose=surface("C06",(57,47,318,216),(40,49),(.64,.88,.84),13)
    dn=ImageDraw.Draw(nose)
    if driver:
        for x in (9,31):
            dn.ellipse((x-1,37,x+2,40),fill="#f0c58a",outline="#ba9f70")
        dn.rectangle((16,2,24,6),fill="#333d37")
        dn.text((18,1),"0",font=ImageFont.load_default(size=7),fill="#d9ad6f")
    top=surface("C06",(23,325,398,424),(160,40),(.77,.98,.94),21)
    textured_box(a,-80,-20,14,160,40,47,top,nose,side)
    # Chamfered eave and two stepped roof profiles track the two actual ground axes.
    a.box(-80,-20,60,160,40,3,("#758b83","#51645e","#596d64"))
    for x,v,w,d,z in ((-79,-19,158,38,63),(-76,-17,152,34,65)):
        a.box(x,v,z,w,d,2,("#778882","#506a64","#61766b"))
        a.skin(top,(x,v,z+2),(x+w,v,z+2),(x,v+d,z+2))
    for u in (-44,24):
        vent=surface("C06",(243,350,338,392),(28,13),(.82,.96,.9),14)
        textured_box(a,u,-7,67,28,14,4,vent,metal,metal)
    if not driver:
        a.box(-80,-18,14,3,35,46,("#68756e","#424d48","#303e3c"))
    arr=np.array(side)
    r,g,b=arr[:,:,:3].astype(int).transpose(2,0,1)
    keep=(r>106)&(r-b>38)&(g>b+14)
    arr[~keep]=0;arr[:,:,3]//=2
    a.skin(Image.fromarray(arr),(-80,20,61),(80,20,61),(-80,20,14),True)
    if driver:
        for z,v in ((22,-12),(22,12)):
            a.line([(-80,v,z),(-80,v+2,z)],"#ffce82",2,True)
    return a


def season_metal(sprite, seed):
    # Sample the flaked paint from the existing station artwork at the machinery scale.
    # Neutral walls take the rust, enamel signs and illuminated glass retain their hues.
    source = Image.open(SOURCES / "station_objects.png").convert("RGB")
    paint = np.asarray(source.crop((215,146,253,254)).resize((27,76),Image.Resampling.BOX)).astype(float)
    dust = paint.mean(axis=2)
    dust = (dust-np.median(dust))*.38
    image = np.asarray(sprite.image).copy()
    xy = np.indices(image.shape[:2])
    yy=(xy[0]+seed*5)%dust.shape[0]
    xx=(xy[1]+seed*9)%dust.shape[1]
    color=image[:,:,:3].astype(float)
    metal=(image[:,:,3]>180)&(color.max(2)-color.min(2)<41)&(color.mean(2)>42)
    tx=dust[yy,xx]
    # Accumulated dirt in low channels; faded, exposed paint along lit ridges.
    changed=np.clip((color-94)*1.16+87+tx[:,:,None],0,255)
    color[metal]=changed[metal]
    image[:,:,:3]=color.astype("uint8")
    sprite.image=Image.fromarray(image)


# (U,V) in the project's 16-unit/m ground plane; Z is native vertical pixels.
# Centres are the placement convention only. Runtime Y sorting uses the explicit near corner.
SPECS = {
    "cab": (160,40,71), "car": (160,40,71),
    "pillar": (16,16,104), "pier": (16,16,90), "gantry": (120,6,89),
    "bench": (48,12,21), "trunk": (20,12,19), "extinguisher": (4,4,20),
    "lamp": (8,8,73), "clock": (12,10,83), "signal_box": (96,32,90),
    "map": (56,8,60), "relay": (32,14,38), "pump": (80,24,43),
    "shutter": (96,20,92), "signal": (10,8,59), "service_crate": (16,16,16),
    "service_underpass": (160,24,77),
}


def build():
    props={
        "cab":rolling_stock(True), "car":rolling_stock(False),
        "pillar":painted_column(104), "pier":painted_column(90), "gantry":gantry(),
        "bench":station_bench(), "trunk":baggage(), "extinguisher":extinguisher(),
        "lamp":illuminated_post(), "clock":clock(), "signal_box":cabin(), "map":board(),
        "relay":relay(), "pump":pump(), "shutter":shutter(), "signal":signal(),
        "service_crate":standard_crate(), "service_underpass":service_underpass()
    }
    for index,name in enumerate(("clock","signal_box","map","relay","pump","shutter","signal","bench")):
        season_metal(props[name],index)
    records={}
    atlas=Image.new("RGBA",(1024,640))
    emission=Image.new("RGBA",atlas.size)
    shades=Image.new("RGBA",(1024,480))
    sx=sy=shadow_row=0
    x=y=row_h=0
    for name,prop in props.items():
        length,depth,height=SPECS[name]
        foot_uv={"back": (length/2,-depth/2), "right": (length/2,depth/2),
                 "front": (-length/2,depth/2), "left": (-length/2,-depth/2)}
        # Keep the ground inside the exported cell even for suspended signs.
        crop=list(prop.image.getbbox())
        cx,cy=screen(-length/2,depth/2,0)
        crop[3]=max(crop[3],cy)
        albedo=prop.image.crop(crop)
        glow=prop.glow.crop(crop)
        w,h=albedo.size
        if x+w>=atlas.width:
            x=0;y+=row_h+3;row_h=0
        assert y+h<=atlas.height
        pixels=np.array(albedo)
        yy,xx=np.indices((h,w))
        ground_y=cy-np.abs(xx+crop[0]+.5-cx)*.5
        outside=yy+crop[1]+.5>=ground_y
        pixels[outside]=0
        opaque=pixels[:,:,3]>190
        padded=np.pad(opaque,1,constant_values=False)
        inside=padded[1:-1,:-2]&padded[1:-1,2:]&padded[:-2,1:-1]&padded[2:,1:-1]
        rim=opaque & ~inside
        pixels[:,:,:3][rim]=np.rint(pixels[:,:,:3][rim]*.67).astype('uint8')
        atlas.alpha_composite(Image.fromarray(pixels),(x,y))
        emission.alpha_composite(glow,(x,y))
        def point(u,v,z=0):
            px,py=screen(u,v,z)
            return [px-crop[0],py-crop[1]]
        corners={key:point(*uv) for key,uv in foot_uv.items()}
        record={"rect":[x,y,w,h],"size_px":[w,h],
                "footprint_tiles":[length/16,depth/16], "height_m":height/20,"height_px":height,
                "anchor_px":corners["front"],"ground_corners_px":corners,
                "footprint_polygon_px":list(corners.values()),"emits":bool(glow.getbbox())}
        contact=np.asarray(prop.contact.filter(ImageFilter.MaxFilter(3)))
        cast=np.asarray(prop.cast.getchannel("A"))
        alpha=np.maximum(np.rint(cast*.29),np.rint(contact*.43)).astype("uint8")
        mask=Image.fromarray(alpha)
        shadow_bounds=mask.getbbox()
        if shadow_bounds:
            mask=mask.crop(shadow_bounds)
            sw,sh=mask.size
            if sx+sw>shades.width:
                sx=0;sy+=shadow_row+2;shadow_row=0
            assert sy+sh<=shades.height
            shade=Image.new("RGBA",mask.size,(9,23,23))
            shade.putalpha(mask)
            shades.alpha_composite(shade,(sx,sy))
            record["shadow_rect"]=[sx,sy,sw,sh]
            record["shadow_anchor_px"]=[cx-shadow_bounds[0],cy-shadow_bounds[1]]
            sx+=sw+2;shadow_row=max(shadow_row,sh)
        if name=="signal_box":
            def feature(u,v,z,width,high):
                return {"width_m":width/16,"height_m":high/20,
                    "corners_px":[point(u,v,z+high),point(u+width,v,z+high),
                                  point(u+width,v,z),point(u,v,z)]}
            record["facade_features"]={"door":feature(27,16,0,16,40),
                                       "window":feature(-43,16,32,19,24)}
        records[name]=record
        x+=w+3;row_h=max(row_h,h)
    atlas=atlas.crop((0,0,atlas.width,y+row_h))
    emission=emission.crop((0,0,atlas.width,atlas.height))
    shades=shades.crop((0,0,shades.width,sy+shadow_row))
    luma=np.asarray(atlas.convert("L"),dtype=float)
    alpha=np.asarray(atlas.getchannel("A"))
    relief=Image.fromarray(np.where(alpha>150,106+luma*.15,0).astype("uint8"))
    normals=normal_map(relief)
    crate_record=records["service_crate"]
    assert crate_record["size_px"]==[32,32] and crate_record["anchor_px"]==[16,32]
    OUT.mkdir(parents=True,exist_ok=True)
    for name,img in (("scenery",atlas),("scenery_e",emission),("scenery_n",normals),("scenery_shadow",shades)):
        img.save(OUT/(name+".png"),optimize=True)
    (OUT/"scenery.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    build()

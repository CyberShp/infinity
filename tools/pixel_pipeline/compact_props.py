"""Native-scale station furniture, assembled from measured orthographic solids."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from compact_grid import project_local


BLOCK = ("#b5b9ae", "#818c86", "#526465")
STEEL_BLOCK = ("#879d9a", "#657877", "#425a5b")


class Solid:
    """Model with its origin at the far floor corner, dimensions in metres."""

    def __init__(self, footprint, height, project):
        self.project = project
        a, b = footprint
        floor = [project(0, 0, 0), project(a, 0, 0), project(a, b, 0), project(0, b, 0)]
        upper = [project(0, 0, height), project(a, 0, height),
                 project(a, b, height), project(0, b, height)]
        left = min(x for x, _ in floor) - 3
        top = min(y for _, y in upper) - 3
        right = max(x for x, _ in floor) + 4
        bottom = max(y for _, y in floor) + 4
        self.origin = (-left, -top)
        self.art = Image.new("RGBA", (right-left, bottom-top))
        self.emission = Image.new("RGBA", self.art.size)
        self.draw = ImageDraw.Draw(self.art)
        self.floor = [self.xy(0, 0, 0), self.xy(a, 0, 0), self.xy(a, b, 0), self.xy(0, b, 0)]
        self.anchor = self.floor[2]

    def xy(self, a, b, z):
        x, y = self.project(a, b, z)
        return x + self.origin[0], y + self.origin[1]

    def face(self, vertices, color):
        self.draw.polygon([self.xy(*p) for p in vertices], fill=color)

    def line(self, vertices, color, width=1):
        self.draw.line([self.xy(*p) for p in vertices], fill=color, width=width)

    def box(self, a0, b0, z0, a1, b1, z1, colors):
        top, left, right = colors
        self.face([(a0,b1,z1),(a1,b1,z1),(a1,b1,z0),(a0,b1,z0)], left)
        self.face([(a1,b1,z1),(a1,b0,z1),(a1,b0,z0),(a1,b1,z0)], right)
        self.face([(a0,b0,z1),(a1,b0,z1),(a1,b1,z1),(a0,b1,z1)], top)

    def skin(self, panel, top_left, top_right, bottom_left, emission=False):
        """Rasterize a rectified material on its model plane, using pixel centres."""
        p = np.array(self.xy(*top_left))
        ex = np.array(self.xy(*top_right)) - p
        ey = np.array(self.xy(*bottom_left)) - p
        hull = np.array([p, p+ex, p+ey, p+ex+ey])
        lo, hi = hull.min(axis=0), hull.max(axis=0)
        xx, yy = np.meshgrid(np.arange(lo[0], hi[0]+1), np.arange(lo[1], hi[1]+1))
        det = ex[0]*ey[1] - ex[1]*ey[0]
        if not det:
            return
        x, y = xx+.5-p[0], yy+.5-p[1]
        u = (x*ey[1]-y*ey[0])/det
        v = (ex[0]*y-ex[1]*x)/det
        valid = (u>=0)&(u<1)&(v>=0)&(v<1)
        patch = np.zeros((*xx.shape, 4), dtype="uint8")
        patch[valid] = np.asarray(panel)[(v[valid]*panel.height).astype(int),
                                         (u[valid]*panel.width).astype(int)]
        target = self.emission if emission else self.art
        target.alpha_composite(Image.fromarray(patch), tuple(lo))


def _pillar_block(s, height):
    s.box(0, 0, 0, 1, 1, .16, STEEL_BLOCK)
    s.box(.05, .05, .16, .95, .95, 1.15, STEEL_BLOCK)
    s.box(.06, .06, 1.15, .94, .94, height-.13, BLOCK)
    s.box(0, 0, height-.13, 1, 1, height, STEEL_BLOCK)


def _bench_block(s):
    for b in (.30, 1.65):
        s.box(.09, b, 0, .54, b+.10, .06, STEEL_BLOCK)
        s.box(.22, b, .06, .44, b+.10, .42, STEEL_BLOCK)
    s.box(.08, .02, .35, .64, 1.98, .45, BLOCK)
    s.box(.02, .02, .44, .10, 1.98, .85, BLOCK)


def _luggage_block(s):
    s.box(0, 0, 0, .42, .70, .30, STEEL_BLOCK)
    s.box(.03, .08, .30, .36, .64, .55, BLOCK)


def _extinguisher_block(s):
    s.box(.01, .01, 0, .19, .19, .42, STEEL_BLOCK)
    s.box(.05, .05, .42, .16, .16, .52, STEEL_BLOCK)
    s.box(.04, .01, .52, .14, .18, .58, BLOCK)


def _gantry_block(s, depth, span, top):
    s.box(0, 0, top-.15, depth, span, top, STEEL_BLOCK)
    for b in (1.4, 4.5):
        s.box(.035, b, top-.35, .14, b+.11, top-.15, STEEL_BLOCK)
    s.box(.01, .68, top-.98, depth, 5.32, top-.32, BLOCK)


def render_block(name, footprint, height, project):
    """Return complete untextured silhouettes for checking the bay at native scale."""
    solid = Solid(footprint, height, project)
    if name.startswith("pillar_"):
        _pillar_block(solid, height)
    elif name == "bench":
        _bench_block(solid)
    elif name == "fire_extinguisher":
        _extinguisher_block(solid)
    elif name == "luggage":
        _luggage_block(solid)
    elif name == "gantry_sign":
        _gantry_block(solid, *footprint, height)
    return solid


DIMENSIONS = {
    "pillar_left": ((1, 1), 3.7),
    "pillar_right": ((1, 1), 3.7),
    "bench": ((.65, 2), .85),
    "fire_extinguisher": ((.20, .20), .58),
    "luggage": ((.42, .70), .55),
    "gantry_sign": ((.1875, 6), 3.48),
}


def render_prop(name, textured=False):
    footprint, height = DIMENSIONS[name]
    solid = render_block(name, footprint, height, project_local)
    a, b = footprint
    meta = {
        "footprint_tiles": list(footprint),
        "height_m": height,
        "height_px": -project_local(0, 0, height)[1],
        "footprint_polygon_px": [list(p) for p in solid.floor],
        "anchor_px": list(solid.anchor),
    }
    if name.startswith("pillar_"):
        # Cover is the continuous post shared by the capital, shaft and plinth.
        cover = [(0,.94,0),(0,.94,height-.1),(.06,.06,height-.1),
                 (.94,.06,height-.1),(.94,.06,0),(.94,.94,0)]
        if name == "pillar_left":
            meta["sconce_px"] = list(solid.xy(.51, .94, 2.62))
    elif name == "gantry_sign":
        # The suspended assembly is measured separately from its elevation.
        meta["clearance_m"] = round(height-.98, 2)
        meta["assembly_height_m"] = .98
        meta["assembly_height_px"] = meta["height_px"] + project_local(0, 0, height-.98)[1]
        meta["inscription"] = "B2 零号站台"
        meta["light_px"] = list(solid.xy(a, b/2, height-.64))
        cover = []
    elif name == "bench":
        meta["seat_height_m"] = .45
        meta["seat_height_px"] = -project_local(0, 0, .45)[1]
        meta["contact_polygons_px"] = [
            [list(solid.xy(uu,vv,0)) for uu,vv in
             ((.09,v),(.54,v),(.54,v+.10),(.09,v+.10))] for v in (.30,1.65)]
        cover = [(.08,.02,.37),(.08,.02,.83),(.08,1.98,.83),
                 (.08,1.98,.45),(.64,1.98,.35),(.64,.02,.35)]
    elif name == "luggage":
        meta["bottom_height_m"] = .30
        cover = [(0,b,0),(0,b,.30),(.03,.64,.55),(.03,.08,.55),
                 (.36,.08,.55),(a,0,.30),(a,0,0),(a,b,0)]
    else:
        cover = [(0,b,0),(0,b,.39),(.08,.17,.56),(.14,.03,.56),
                 (a,0,.40),(a,0,0),(a,b,0)]
    if cover:
        meta["shot_cover_polygon_px"] = [list(solid.xy(*p)) for p in cover]
    if textured:
        solid.art.paste((0,0,0,0), (0,0,*solid.art.size))
        if name.startswith("pillar_"):
            _pillar(solid,height,name=="pillar_left")
        elif name=="bench":
            _bench(solid)
        elif name=="fire_extinguisher":
            _extinguisher(solid)
        elif name=="luggage":
            _luggage(solid)
        elif name=="gantry_sign":
            _gantry(solid,height)
    light = solid.emission if solid.emission.getbbox() else None
    return solid.art, light, meta


# Quadrilaterals on the artist's original material sheet. Sampling the enamel,
# joints and printed notices face by face lets each follow the new projection.
SHEET_PATH = Path(__file__).resolve().parents[2] / "design/pixel_2d/sources/station_objects.png"
SWATCHES = {
    # relative to each tight study crop; corners run TL, BL, BR, TR
    "concrete_light": ((198,12), ((19,46),(17,362),(72,377),(72,58))),
    "concrete_dark": ((198,12), ((75,58),(75,376),(117,354),(117,35))),
    "enamel_light": ((198,12), ((17,373),(16,442),(73,458),(73,391))),
    "enamel_dark": ((198,12), ((77,389),(77,457),(121,432),(121,371))),
    "stone_top": ((198,12), ((21,42),(73,54),(115,34),(69,24))),
    "iron_beam": ((1061,184), ((35,32),(35,59),(400,126),(400,101))),
    "destination": ((1061,184), ((50,111),(49,205),(394,267),(393,173))),
    "seat": ((564,179), ((156,186),(213,211),(300,181),(253,156))),
    "seat_back": ((564,179), ((152,97),(164,178),(249,151),(238,66))),
    "end_case": ((1101,693), ((20,157),(20,261),(119,296),(119,191))),
    "long_case": ((1101,693), ((128,193),(128,293),(345,243),(344,142))),
    "case_top": ((1101,693), ((115,168),(145,180),(328,136),(296,126))),
    "leather_end": ((1101,693), ((62,67),(62,140),(129,156),(129,85))),
    "leather_long": ((1101,693), ((137,88),(137,157),(291,120),(292,54))),
    "leather_top": ((1101,693), ((64,57),(134,77),(282,46),(211,22))),
}


@lru_cache(maxsize=1)
def _source():
    with Image.open(SHEET_PATH) as original:
        return original.convert("RGB")


@lru_cache(maxsize=40)
def _sample(key, width, height):
    (x,y), corners = SWATCHES[key]
    quad = tuple(coord for u,v in corners for coord in (x+u,y+v))
    # Sample the old painting once per visible native texel. Reduce the four
    # interior samples together to keep rust freckles and serifs at this density.
    texture = _source().transform((width*2,height*2), Image.Transform.QUAD, quad,
                                  resample=Image.Resampling.BILINEAR)
    return texture.resize((width,height), Image.Resampling.BOX).convert("RGBA")


def _box_faces(s, a0, b0, z0, a1, b1, z1, keys):
    left, right, top = keys
    w1 = max(1, int(round((a1-a0)*32)))
    w2 = max(1, int(round((b1-b0)*32)))
    h = max(1, s.xy(0,0,z0)[1]-s.xy(0,0,z1)[1])
    if left:
        s.skin(_sample(left,w1,h),(a0,b1,z1),(a1,b1,z1),(a0,b1,z0))
    if right:
        s.skin(_sample(right,w2,h),(a1,b1,z1),(a1,b0,z1),(a1,b1,z0))
    if top:
        s.skin(_sample(top,w2,w1),(a0,b1,z1),(a0,b0,z1),(a1,b1,z1))


IRON = ("#65716c", "#404c4d", "#2d3d42")
STONE = ("#a5a391", "#8d8977", "#536161")
ENAMEL = ("#677f7c", "#536a65", "#3a5153")
LEATHER = ("#916c4a", "#765037", "#543e32")


def _pillar(s, height, left):
    s.box(0, 0, 0, 1, 1, .16, IRON)
    _box_faces(s,0,0,0,1,1,.16,("enamel_light","enamel_dark","stone_top"))
    s.box(.05,.05,.16,.95,.95,1.15, ENAMEL)
    _box_faces(s,.05,.05,.16,.95,.95,1.15,("enamel_light","enamel_dark",None))
    s.line([(.05,.95,1.15),(.95,.95,1.15)], "#907f62")
    s.line([(.95,.95,1.15),(.95,.05,1.15)], "#627171")
    s.box(.06,.06,1.15,.94,.94,height-.13, STONE)
    _box_faces(s,.06,.06,1.15,.94,.94,height-.13,("concrete_light","concrete_dark",None))
    # Cast iron capital with a worn top flange and two sunk fasteners per side.
    s.box(0,0,height-.13,1,1,height, IRON)
    _box_faces(s,0,0,height-.13,1,1,height,("iron_beam","enamel_dark","stone_top"))
    s.line([(0,1,height),(1,1,height)],"#acaa8e")
    s.line([(1,1,height),(1,0,height)],"#737e76")
    for t in (.16,.83):
        x,y=s.xy(t,1,height-.07)
        s.draw.point((x,y),fill="#b0a58c")
        x,y=s.xy(1,t,height-.07)
        s.draw.point((x,y),fill="#657877")
    if left:
        # Exposed conduit terminates in a cast, guarded maintenance bulkhead.
        # Its tilt comes from the wall plane and its light lives inside the lens.
        s.line([(.26,.95,height-.15),(.26,.95,2.98),(.48,.95,2.90),(.48,.95,2.76)],
               "#394649",width=2)
        s.line([(.24,.95,height-.16),(.24,.95,3.02)],"#807e6d")
        for z in (3.42,3.10):
            s.line([(.19,.95,z),(.31,.95,z)],"#a09a83")
        lens=Image.new("RGBA",(15,12))
        d=ImageDraw.Draw(lens)
        d.rounded_rectangle((0,0,14,11),radius=4,fill="#363e39",outline="#68665a")
        d.rounded_rectangle((1,1,13,10),radius=4,fill="#9c7b50",outline="#51473b")
        d.rounded_rectangle((3,2,11,9),radius=3,fill="#ffc475",outline="#bb8051")
        d.rectangle((5,3,9,8),fill="#ffe0a0")
        for x in (4,8,11):
            d.line((x,2,x,9),fill="#7c6a51")
            d.point((x,3),fill="#c5a277")
        d.line((2,5,12,5),fill="#a27f55")
        d.point((1,5),fill="#d0b387")
        coords=((.31,.945,2.76),(.73,.945,2.76),(.31,.945,2.49))
        s.skin(lens,*coords)
        glow=np.array(lens)
        glow[(glow[:,:,0]<200) | (glow[:,:,1]<130)] = 0
        s.skin(Image.fromarray(glow),*coords,emission=True)
    else:
        # Ceramic column number in a recessed fixing plate above the notice.
        badge = Image.new("RGBA", (15,9), "#2e4648")
        d=ImageDraw.Draw(badge)
        d.rectangle((0,0,14,8),outline="#b0a388")
        for i,glyph in enumerate((("110","101","110","101","110"),
                                  ("110","001","010","100","111"))):
            for y,line in enumerate(glyph):
                for x,c in enumerate(line):
                    if c=="1":
                        d.point((3+x+5*i,2+y),fill="#ead2aa")
        s.skin(badge,(.27,.945,3.20),(.72,.945,3.20),(.27,.945,2.96))


def _bench(s):
    # Two bolted transverse steel feet support a continuous beam under three seats.
    for b in (.30,1.65):
        s.box(.09,b,0,.54,b+.10,.05,IRON)
        s.line([(.09,b+.10,.05),(.54,b+.10,.05)],"#91928a")
        s.box(.27,b,.05,.39,b+.10,.41,IRON)
        s.line([(.27,b+.10,.07),(.27,b+.10,.36)],"#7c8177")
    s.box(.28,.12,.30,.38,1.88,.38,IRON)
    # Rolled front lip, curved inside corner and three separately pressed backrests.
    for lo,hi in ((.02,.64),(.69,1.31),(1.36,1.98)):
        s.box(.08,lo,.36,.64,hi,.45,IRON)
        s.skin(_sample("seat",22,18),(.10,hi,.45),(.10,lo,.45),(.64,hi,.45))
        s.line([(.63,hi,.45),(.63,lo,.45)],"#aa8b65")
        s.line([(.64,hi,.40),(.64,lo,.40)],"#534d41")
        s.face([(.03,hi,.85),(.03,lo,.85),(.16,lo,.46),(.16,hi,.46)],"#485757")
        s.skin(_sample("seat_back",23,20),(.04,hi,.85),(.04,lo,.85),(.16,hi,.46))
        s.line([(.02,hi,.85),(.02,lo,.85)],"#a19376")
        s.line([(.05,hi,.82),(.15,hi,.49),(.20,hi,.46),(.58,hi,.46)],
               "#7c7464")
    for b in (.04,1.96):
        loop = [(.08,b,.68),(.15,b,.68),(.58,b,.66),(.63,b,.61),(.63,b,.42)]
        s.line(loop,"#2e3c3e",width=3)
        s.line(loop,"#9d937b")
        s.line([(.59,b,.63),(.59,b,.47)],"#6a7069")


def _luggage(s):
    s.box(0,0,0,.42,.70,.30, LEATHER)
    _box_faces(s,0,0,0,.42,.70,.30,("end_case","long_case","case_top"))
    s.line([(0,.70,.29),(.42,.70,.29)], "#aa8861")
    s.line([(.42,.70,.29),(.42,0,.29)], "#896b4e")
    s.box(.03,.08,.30,.36,.64,.55, LEATHER)
    _box_faces(s,.03,.08,.30,.36,.64,.55,("leather_end","leather_long","leather_top"))
    for b in (.18,.52):
        s.line([(.03,b,.55),(.36,b,.55)],"#644530",width=2)
        s.line([(.36,b,.55),(.36,b,.33)],"#624733")
        s.line([(.36,b,.46),(.36,b,.42)],"#d0a66a")
    s.line([(.03,.64,.54),(.36,.64,.54)],"#b99970")


def _extinguisher(s):
    x,y = s.xy(.10,.10,0)
    # The rounded bottle is rotationally symmetric. Its authored valve and hose
    # can be sampled intact at the measured 24-pixel height of this appliance.
    with Image.open(SHEET_PATH) as sheet:
        source = sheet.crop((695,735,831,999))
    alpha = source.getchannel("A").point(lambda n: 255 if n>=174 else 0)
    source.putalpha(alpha)
    source = source.crop(alpha.getbbox())
    height = -project_local(0,0,.58)[1]
    width = round(height*source.width/source.height)
    body = source.resize((width,height),Image.Resampling.BOX)
    body.putalpha(body.getchannel("A").point(lambda v: 255 if v>=112 else 0))
    # Two short hooks attach the can to the column immediately behind it.
    s.line([(.015,.13,.39),(.08,.13,.39)],"#8b8e82",width=2)
    s.line([(.015,.13,.22),(.08,.13,.22)],"#626b65")
    s.art.alpha_composite(body,(x-width//2,y-height+1))


def _gantry(s, top):
    a,b=.1875,6
    s.box(0,0,top-.15,a,b,top,IRON)
    _box_faces(s,0,0,top-.15,a,b,top,("enamel_light","iron_beam","iron_beam"))
    s.line([(0,b,top),(0,0,top)],"#a89475")
    s.line([(a,b,top),(a,0,top)],"#948472")
    for v in (.035,5.82):
        s.box(0,v,top-.19,a,v+.14,top,IRON)
        s.line([(a,v+.14,top),(a,v+.14,top-.13)],"#867c6a")
    for v in (1.4,4.5):
        s.box(.035,v,top-.36,.14,v+.11,top-.12,IRON)
        s.line([(.14,v+.11,top-.15),(.14,v+.11,top-.31)],"#9b896c")
    s.box(.01,.68,top-.98,a,5.32,top-.32,IRON)
    # The inscription and fasteners share a single rectified lightbox plane.
    panel = _destination_panel()
    coords=((a,5.32,top-.32),(a,.68,top-.32),(a,5.32,top-.98))
    s.skin(panel,*coords)
    _box_faces(s,.01,.68,top-.98,a,5.32,top-.32,(None,None,"iron_beam"))
    s.line([(.01,5.32,top-.32),(.01,.68,top-.32)],"#a59c83")
    s.line([(a,5.32,top-.98),(a,.68,top-.98)],"#282e2c")
    glow=np.array(panel)
    red,green,blue=glow[:,:,:3].astype(int).transpose(2,0,1)
    glow[(red<175)|(red-blue<62)|(green<100)]=0
    s.skin(Image.fromarray(glow),*coords,emission=True)


def _destination_panel():
    """Aged lightbox with amber, native-size strokes on a ruled enamel face."""
    panel = _sample("destination",148,27).copy()
    # A clear patch between the text and rivets supplies the original enamel.
    # Its low-frequency oxide mottling survives beneath the illuminated lettering.
    blank = _source().crop((1061+155,184+145,1061+170,184+197)).resize((15,20),Image.Resampling.BOX)
    yy,xx = np.indices((21,138))
    enamel = np.array(blank)[yy%20,xx%15].astype(float)
    shade = 1.04 + .04*np.sin((xx+yy+8)/17)
    pigment = (enamel*.38 + np.array([37,28,20])*.62)*shade[:,:,None]
    panel.paste(Image.fromarray(np.clip(pigment,0,255).astype("uint8")), (5,3))
    lettering = Image.new("L",panel.size)
    pen = ImageDraw.Draw(lettering)
    def strokes(at,paths,width=1):
        x,y=at
        for line in paths:
            pen.line([(x+u,y+v) for u,v in line],fill=255,width=width)
    # Stations traditionally give the level code a heavier, condensed numeral.
    strokes((10,5),[
        [(0,0),(0,16)], [(0,0),(6,0),(8,2),(8,5),(6,7),(0,7)],
        [(1,7),(7,7),(9,9),(9,13),(7,16),(0,16)]],2)
    strokes((24,5),[
        [(0,3),(2,0),(7,0),(9,2),(9,5),(1,14),(1,16),(10,16)]],2)
    # 雨 + 令. The two pairs of raindrops each retain a dark row between them.
    strokes((49,4),[
        [(2,0),(13,0)],[(8,0),(8,7)],[(0,6),(0,2),(15,2),(15,6)],
        [(3,4),(5,4)],[(3,6),(5,6)],[(10,4),(12,4)],[(10,6),(12,6)],
        [(0,11),(4,9),(7,7),(9,7),(12,9),(15,10)],[(7,10),(9,11)],
        [(3,12),(12,12),(8,15)],[(6,14),(10,17)]])
    strokes((72,5),[
        [(2,0),(13,0),(13,5),(2,5),(2,0)],[(0,8),(15,8)],
        [(4,8),(3,11),(12,11),(11,16),(7,16)]])
    strokes((95,4),[
        [(3,1),(4,3)],[(0,5),(7,5)],[(1,7),(2,13)],[(6,7),(4,13)],
        [(0,15),(7,13)],[(10,0),(10,9)],[(10,4),(15,4)],
        [(8,9),(15,9),(15,17)],[(8,9),(8,17)],[(8,16),(15,16)]])
    strokes((118,4),[
        [(7,0),(4,4),(1,7),(13,6)],[(10,3),(15,8)],
        [(2,10),(14,10),(14,17)],[(2,10),(2,17)],[(2,16),(14,16)]])
    # Glass edge and restrained aureole, all at native pixel resolution.
    distance = np.asarray(lettering.filter(ImageFilter.MaxFilter(3))) > 0
    pixels = np.array(panel)
    lit = np.asarray(lettering)>0
    pixels[distance,:3] = np.clip(pixels[distance,:3].astype(float)*.6 + [82,46,16],0,255)
    pixels[lit,:3] = (255,208,133)
    return Image.fromarray(pixels)

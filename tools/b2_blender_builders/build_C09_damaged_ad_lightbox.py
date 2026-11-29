"""Build the C09 lightbox in Blender 5.2.1. Distances are metres, the display faces -Y.

Run the texture generator first, then run Blender --background --python-exit-code 1
--python <this file>. System Python can measure the authored mesh with --check-geometry.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

ASSET = 'C09_damaged_ad_lightbox'
HERE = Path(__file__).resolve().parent
TEXTURES = HERE / 'textures' / ASSET
GLB = HERE.parents[1] / 'godot' / 'assets' / 'b2_props' / 'active' / (ASSET + '.glb')


X = (1, 0, 0)
Y = (0, 1, 0)
Z = (0, 0, 1)
FRONT = (0, -1, 0)


@dataclass
class Part:
    name: str
    material: str
    vertices: np.ndarray
    faces: list
    uvs: list | None = None
    smooth: list | None = None


def round_rect(x0, z0, x1, z1, radius, steps=5):
    """CCW two-dimensional profile with tangent quarter-circle corners."""
    centers = ((x1-radius, z0+radius), (x1-radius, z1-radius),
               (x0+radius, z1-radius), (x0+radius, z0+radius))
    return np.array([(x + radius*math.cos(a), z + radius*math.sin(a))
                     for i, (x, z) in enumerate(centers)
                     for a in np.linspace((i-1)*math.pi/2, i*math.pi/2, steps+1)])


def bridge(first, second, size):
    return [(first+j, first+(j+1)%size, second+(j+1)%size, second+j) for j in range(size)]


def pressing(name, material, outline, front, u, v, depth, bevel=0):
    """Extrude a flat sheet or casting, rolling both boundary edges through 90 degrees."""
    poly = np.asarray(outline, dtype=float)
    twice_area = np.dot(poly[:, 0], np.roll(poly[:, 1], -1)) - np.dot(poly[:, 1], np.roll(poly[:, 0], -1))
    if twice_area < 0:
        poly = poly[::-1]
    edges = np.roll(poly, -1, axis=0) - poly
    edges /= np.linalg.norm(edges, axis=1)[:, None]
    inward = np.column_stack((-edges[:, 1], edges[:, 0]))
    prior = np.roll(inward, 1, axis=0)
    offset = (prior+inward) / (1+(prior*inward).sum(axis=1)[:, None])
    fillet = min(bevel, depth*.45)
    profile = [(0., 0.), (depth, 0.)]
    if fillet:
        angles = np.linspace(0, math.pi/2, 4)
        arc = [(fillet*(1-math.cos(t)), fillet*(1-math.sin(t))) for t in angles]
        profile = arc + [(depth-d, inset) for d, inset in reversed(arc)]
    # Ring order goes from back to front. The cap at the front has the outline's winding.
    u, v = np.asarray(u), np.asarray(v)
    normal = np.cross(u, v)
    rings = []
    for d, inset in reversed(profile):
        line = poly + offset*inset
        rings.append(np.asarray(front) + line[:, :1]*u + line[:, 1:]*v - d*normal)
    n = len(poly)
    faces = [tuple(reversed(range(n)))]
    for layer in range(len(rings)-1):
        faces.extend(bridge(layer*n, (layer+1)*n, n))
    faces.append(tuple(range((len(rings)-1)*n, len(rings)*n)))
    return Part(name, material, np.vstack(rings), faces)


def turned(name, material, base, axis, profile, sides=24, phase=0.0):
    """Machine a closed piece from (distance along axis, radius) stations."""
    axis = np.asarray(axis, dtype=float)
    axis /= np.linalg.norm(axis)
    guide = Z if abs(axis[2]) < .9 else Y
    a = np.cross(guide, axis)
    a /= np.linalg.norm(a)
    b = np.cross(axis, a)
    angles = np.arange(sides)*math.tau/sides + phase
    circle = np.column_stack((np.cos(angles), np.sin(angles)))
    radial = circle[:, :1]*a + circle[:, 1:]*b
    rings = [np.asarray(base) + axis*h + r*radial for h,r in profile]
    faces = [tuple(reversed(range(sides)))]
    smooth = [False]
    for i, ((h0, r0), (h1, r1)) in enumerate(zip(profile, profile[1:])):
        faces.extend(bridge(i*sides, (i+1)*sides, sides))
        smooth.extend([sides > 8 and abs(h1-h0) > .3*abs(r1-r0)]*sides)
    faces.append(tuple(range((len(rings)-1)*sides, len(rings)*sides)))
    smooth.append(False)
    return Part(name, material, np.vstack(rings), faces, smooth=smooth)


def bezel(name, material, sections):
    """Sweep a section from the outside rear edge towards the opening and back."""
    rings = []
    for half_width, bottom, top, radius, y in sections:
        shape = round_rect(-half_width, bottom, half_width, top, radius, steps=6)
        rings.append(np.column_stack((shape[:, 0], np.full(len(shape), y), shape[:, 1])))
    n = len(rings[0])
    faces = [face for i in range(len(rings)) for face in bridge(i*n, (i+1)%len(rings)*n, n)]
    return Part(name, material, np.vstack(rings), faces)


def panel(name, material, x0, z0, x1, z1, y, depth, radius, edge):
    return pressing(name, material, round_rect(x0, z0, x1, z1, radius),
                    (0,y,0), X, Z, depth, edge)


def fastener(name, where, normal, radius, angle=0, washer=True):
    """Captive weather washer and solid six-flat head with a blind hexagonal socket."""
    if washer:
        yield turned(name+' rolled washer', 'hardware', where, normal,
                     [(h*radius,r*radius) for h,r in
                      ((0,.88),(.04,.97),(.12,1),(.20,.97),(.22,.86))], 20)
    start = .16 if washer else 0
    profile = [(h*radius, r*radius) for h,r in
               ((start,.65),(start+.10,.8),(start+.43,.8),(start+.53,.67),
                (start+.53,.32),(start+.47,.27),(start+.26,.27))]
    yield turned(name+' hex head', 'hardware', where, normal, profile, 6, angle)


def casework():
    # The broad drawn pan supports the poster, but never reaches the optical stack.
    yield panel('Drawn steel rear pan', 'steel', -1.165,.014,1.165,1.189,
                -.016,.092,.033,.004)
    yield bezel('Rolled case perimeter', 'steel', [
        (1.151,.017,1.182,.037,.077),(1.168,.005,1.193,.036,.072),
        (1.174,0,1.199,.034,.063),(1.174,0,1.199,.034,-.043),
        (1.170,.004,1.195,.033,-.055),(1.151,.021,1.184,.028,-.062),
        (1.117,.047,1.178,.021,-.062),(1.099,.052,1.171,.016,-.042),
        (1.099,.052,1.171,.016,.010),(1.133,.022,1.180,.029,.077)])
    yield bezel('Door joint shadow seam', 'gasket', [
        (1.168,.006,1.201,.031,-.054),(1.169,.005,1.202,.032,-.065),
        (1.163,.009,1.199,.030,-.068),(1.145,.020,1.191,.025,-.064)])
    yield bezel('Bevelled hinged steel door', 'steel', [
        (1.166,.007,1.203,.030,-.066),(1.170,.003,1.207,.031,-.072),
        (1.170,.003,1.207,.031,-.082),(1.167,.006,1.206,.030,-.087),
        (1.161,.012,1.202,.029,-.091),(1.107,.048,1.179,.020,-.091),
        (1.099,.054,1.177,.018,-.088),(1.092,.059,1.175,.016,-.080),
        (1.092,.059,1.176,.016,-.069),(1.103,.049,1.185,.019,-.064)])
    yield bezel('Black glazing compression gasket', 'gasket', [
        (1.101,.050,1.183,.018,-.073),(1.098,.054,1.181,.018,-.080),
        (1.092,.058,1.178,.015,-.085),(1.087,.062,1.174,.012,-.084),
        (1.083,.066,1.170,.010,-.079),(1.083,.066,1.170,.010,-.072)])
    yield panel('Dark enamel reflector tray', 'backing', -1.103,.050,1.103,1.181,
                -.032,.010,.017,.0014)
    # The hood has a folded nose, a shadow gap underneath and a hem returning under the lip.
    hood_profile = [(-.110,1.204),(-.106,1.202),(-.101,1.202),(-.101,1.206),
                    (-.090,1.208),(.072,1.209),(.078,1.213),(.076,1.218),
                    (-.093,1.214),(-.106,1.212),(-.110,1.208)]
    yield pressing('Rain hood with returned drip edge', 'bracket', hood_profile,
                   (1.20,0,0), Y, Z, 2.40,.0016)
    for s in (-1,1):
        # Welded mounting shoes join the casing crown (1.199) to the hood underside.
        yield pressing('Hood welded mounting shoe', 'bracket',
                       round_rect(-.052,-.043,.052,.043,.005,steps=2),
                       (s*.82,.010,1.211),X,Y,.015,.0015)
        contour = np.array([(-.103,1.200),(-.107,1.207),(-.092,1.216),
                            (.068,1.220),(.070,1.213),(-.089,1.209)])
        contour[:,0] *= s
        yield pressing('Folded hood end cap', 'hardware', contour,
                       (1.197*s,0,0),(0,s,0),Z,.018,.001)


def perimeter():
    # Ten fasteners on each horizontal member plus six on each vertical member.
    bolts = [(x,z) for z in (.032,1.190) for x in np.linspace(-1.138,1.138,10)]
    bolts += [(s*1.140,z) for s in (-1,1) for z in (.151,.344,.485,.744,.957,1.066)]
    for i,(x,z) in enumerate(bolts):
        in_gusset = i in (0,9,10,19)
        yield from fastener(f'Door perimeter {i+1:02d}', (x,-.095 if in_gusset else -.091,z),
                            FRONT, .010, angle=(i*.731)%math.tau)
    # Dressed L-shaped corner fishplates, with short overlapping weld ripples on their tails.
    shape = np.array([(0,0),(.142,0),(.148,.006),(.138,.023),(.035,.023),
                      (.023,.035),(.023,.105),(.012,.117),(0,.110)])
    for sx in (-1,1):
        for sz in (-1,1):
            x0 = sx*1.155
            z0 = .015 if sz==1 else 1.199
            corners = np.column_stack((x0-sx*shape[:,0], z0+sz*shape[:,1]))
            yield pressing('Welded corner fishplate','bracket',corners,(0,-.095,0),X,Z,.005,.0008)
            for base, axis, length in [((x0-sx*.130,-.0916,z0+sz*.021),(-sx,0,0),.012),
                                        ((x0-sx*.021,-.0916,z0+sz*.073),(0,0,sz),.028)]:
                # A shallow weld laid along the edge rather than beads floating over the plate.
                profile = [(i*length/24, .0020+.00048*math.sin(i*math.pi/2-.40)) for i in range(25)]
                yield turned('Scalloped corner weld','bracket',base,axis,profile,10)


def optical_stack():
    width, bottom, top = 2.164,.067,1.143
    x0, x1 = -width/2, width/2
    uv = [(0.,0.),(1.,0.),(1.,1.),(0.,1.)]
    verts = [(x0,-.034,bottom),(x1,-.034,bottom),(x1,-.034,top),(x0,-.034,top)]
    yield Part('Printed paper insert', 'poster', np.array(verts), [(0,1,2,3)], [uv])
    # Laminated pane: a single optical front, four ground edges and a back-facing rear surface.
    x0,x1,z0,z1 = -1.093,1.093,.057,1.179
    verts = [(x,y,z) for y in (-.078,-.072) for x,z in ((x0,z0),(x1,z0),(x1,z1),(x0,z1))]
    faces = [(0,1,2,3),(7,6,5,4)] + bridge(4,0,4)
    # Side UVs sample the boundary of the same sheet. The enclosed rear uses its front registration.
    du = .006/(x1-x0)
    dv = .006/(z1-z0)
    edge_uv = [[(0,dv),(1,dv),(1,0),(0,0)],[(1-du,0),(1-du,1),(1,1),(1,0)],
               [(1,1-dv),(0,1-dv),(0,1),(1,1)],[(du,1),(du,0),(0,0),(0,1)]]
    yield Part('Six millimetre laminated display pane','glass',np.array(verts),faces,
               [uv,list(reversed(uv))]+edge_uv)
    # Both sockets sit in the top strip, above the printed insert and behind the glass.
    z, y = 1.1565,-.052
    yield panel('Top lampholder shadow tray','backing',-1.077,1.142,.994,1.174,
                -.039,.005,.005,.001)
    for key, a, b in [('tube_lit',-1.015,-.055),('tube_dead',.035,.925)]:
        r = .010
        length = b-a
        yield turned(key+' phosphor envelope',key,(a,y,z),X,
                     [(0,.007),(.004,.009),(.010,r),(length-.010,r),(length-.004,.009),(length,.007)],24)
        for end, sign in [(a,-1),(b,1)]:
            axis = (sign,0,0)
            yield turned('Crimped fluorescent ferrule','hardware',(end-sign*.005,y,z),axis,
                         [(0,.0102),(.002,.0114),(.003,.0118),(.010,.0118),(.011,.0110)],20)
            yield turned('Stepped porcelain socket','ceramic',(end+sign*.005,y,z),axis,
                         [(0,.010),(.002,.013),(.006,.013),(.006,.014),(.011,.014),
                          (.013,.0125),(.021,.0125),(.023,.011)],24)
            yield panel('Lampholder foot','bracket',end-.018,1.143,end+.018,1.172,
                        -.051,.015,.004,.001)


def key_plug(name, base, axis, radius):
    """Cut a vertical keyway into the face of the round lock plug. The well has a real floor."""
    axis = np.asarray(axis)
    upwards = np.asarray(Z)
    across = np.cross(upwards,axis)
    angles = np.arange(32)*math.tau/32
    ring = np.column_stack((np.cos(angles), np.sin(angles)))
    # The ray intersects a long rectangular slot; its ends have a small chamfer.
    dist = 1/np.maximum(abs(ring[:,0])/.135, abs(ring[:,1])/.57)
    throat = ring*dist[:,None]
    throat[:,0] += .075*np.clip(throat[:,1]*6, -1,1)
    front = np.asarray(base)
    contours = ((ring*.96,-.001),(ring,0),(ring*.93,.0007),(throat,.0007),(throat*.92,-.0030))
    verts = np.vstack([front+axis*h+radius*(uv[:,:1]*across+uv[:,1:]*upwards) for uv,h in contours])
    faces = [f for i in range(4) for f in bridge(i*32,(i+1)*32,32)]
    faces.append(tuple(range(128,160)))
    return Part(name,'hardware',verts,faces)


def service_hardware():
    # The door swings on two three-knuckle hinges. The leaves wrap onto the left return.
    for i, z in enumerate((.282,.872)):
        for x0,x1,y in ((-1.161,-1.133,-.094),(-1.134,-1.111,-.093)):
            yield panel('Hinge leaf', 'bracket',x0,z-.043,x1,z+.043,y,.004,.004,.0009)
        for j,(off,span) in enumerate(((-.042,.025),(-.014,.030),(.019,.024))):
            yield turned('Hinge knuckle','hardware',(-1.133,-.0945,z+off),Z,
                         [(0,.006),(.001,.007),(.002,.0078),(span-.002,.0078),(span,.0068)],20)
        yield turned('Captive hinge pin', 'hardware',(-1.133,-.0945,z-.047),Z,
                     [(0,.0042),(.002,.005),(.088,.005),(.088,.008),(.091,.008),(.093,.006)],18)
        for dx in (-.015,.014):
            for dz in (-.025,.025):
                yield from fastener(f'Hinge {i+1} fixing',(-1.133+dx,-.095,z+dz),FRONT,
                                    .0036,angle=i+dz,washer=False)
    # Lockable inspection plates stand proud of the side. The key cylinder sits in an escutcheon.
    for i, mid in enumerate((.375,.843)):
        outline = round_rect(-.043,mid-.075,.052,mid+.075,.010)
        yield pressing('Side service panel reveal','gasket', outline, (1.175,0,0), Y,Z,.003,.0008)
        yield pressing('Stamped service latch housing','steel',round_rect(-.040,mid-.072,.049,mid+.072,.008),
                       (1.179,0,0),Y,Z,.005,.0018)
        at = (1.179,.003,mid)
        yield turned('Quarter-turn lock escutcheon','bracket',at,X,
                     [(0,.024),(.0015,.025),(.004,.025),(.006,.022),(.006,.014),(.004,.0135)],28)
        yield key_plug('Side latch warded plug',(1.184,.003,mid),X,.013)
        for y in (-.026,.035):
            for dz in (-.055,.055):
                yield from fastener(f'Latch {i+1} fixing',(1.179,y,mid+dz),X,.0042, washer=False)
    # A front access keyhole remains visible when the box is installed flush against a wall.
    p = (1.140,-.091,.609)
    yield turned('Door lock dark bed','gasket',p,FRONT,[(0,.024),(.001,.025),(.002,.025)],28)
    yield turned('Door lock retaining ring','bracket',(p[0],-.093,p[2]),FRONT,
                 [(0,.023),(.002,.0235),(.004,.021),(.004,.014),(.003,.013)],32)
    yield key_plug('Door lock plug',(p[0],-.096,p[2]),FRONT,.013)


def back_mounts():
    # Two opposed folds form a French cleat. The wall flange defines the exact mounting plane.
    for i,z in enumerate((.272,.911)):
        section = [(.073,z-.052),(.081,z-.052),(.082,z-.016),(.109,z+.013),
                   (.110,z+.018),(.110,z+.048),(.103,z+.048),(.103,z+.019),
                   (.075,z-.012)]
        yield pressing('Rear wall cleat rail', 'bracket', section, (.992,0,0),Y,Z,1.984,.0012)
        for x in (-.800,-.290,.290,.800):
            yield from fastener(f'Cleat {i+1} pan anchor',(x,.082,z-.032),Y,.008,
                                angle=x,washer=False)
        for s in (-1,1):
            outline = round_rect(-.034,-.018,.034,.018,.006)
            yield pressing('Cleat end stop','hardware',outline,(s*.978,.094,z-.026),
                           X,(0,0,-1),.013,.0015)
    # Rear service cover sits between the cleat rails and stays below the wall plane.
    yield pressing('Rear cover seam','gasket',round_rect(-.493,-.178,.493,.178,.022),
                   (0,.077,.59),X,(0,0,-1),.0025,.0007)
    yield pressing('Stamped ballast access door','steel',round_rect(-.486,-.170,.486,.170,.018),
                   (0,.081,.59),X,(0,0,-1),.004,.0012)
    for x in (-.452,0,.452):
        for z in (.452,.728):
            yield from fastener('Ballast cover screw',(x,.081,z),Y,.005,angle=x,washer=False)
    for x in (-.418,.418):
        yield pressing('Rear cover stiffener','bracket',round_rect(-.006,-.110,.006,.110,.005),
                       (x,.084,.59),X,(0,0,-1),.004,.0016)


def electrical_entry():
    # Low cast service junction fits above the hood at its wall end. A corrugated top-feed stub
    # enters its left gland; the stub turns down through an adjacent compression fitting.
    jx, jy = .732,.030
    yield pressing('Cast junction body','steel',round_rect(-.086,-.036,.086,.036,.009),
                   (jx,jy,1.242),X,Y,.034,.0028)
    yield pressing('Junction lid seal','gasket',round_rect(-.088,-.037,.088,.037,.010),
                   (jx,jy,1.2435),X,Y,.002,.0007)
    screw_radius = .0043
    lid_top = 1.250 - .53*screw_radius  # The screw crowns define the installation height.
    yield pressing('Bead-edged junction lid','bracket',round_rect(-.089,-.038,.089,.038,.010),
                   (jx,jy,lid_top),X,Y,.0045,.0015)
    for x in (jx-.072,jx+.072):
        for y in (jy-.025,jy+.025):
            yield from fastener('Junction lid captive screw',(x,y,lid_top),Z,screw_radius,washer=False)
    # Highest point of the clamp, the screw crowns and the housing all fit under Z = 1.250 m.
    z = 1.228
    for where, radius in [((jx-.086,jy,z),.014),((jx-.105,jy,z),.013)]:
        yield turned('Compression gland hex','hardware',where,(-1,0,0),
                     [(0,radius*.84),(.002,radius),(.008,radius),(.010,radius*.88)],6)
    yield turned('Conduit gland threaded sleeve','bracket',(jx-.097,jy,z),(-1,0,0),
                 [(0,.010),(.018,.010),(.020,.009)],20)
    # Parallel rings follow a single quarter bend. The ridges form the actual silhouette.
    begin = .335
    curve_radius = .028
    start_z = z-curve_radius
    length = jx-.111-begin-curve_radius
    stations = []
    for theta in np.linspace(0, math.pi/2, 21):
        stations.append((begin+curve_radius*(1-math.cos(theta)), start_z+curve_radius*math.sin(theta),
                         math.sin(theta),math.cos(theta),curve_radius*theta))
    for d in np.linspace(0, length, 1+round(length/.0016))[1:]:
        stations.append((begin+curve_radius+d,z,1.,0.,curve_radius*math.pi/2+d))
    rings=[]
    n=12
    angles=np.arange(n)*math.tau/n
    for x,level,tx,tz,dist in stations:
        r=.0084+.00135*math.cos(dist*math.tau/.008)
        rings.append(np.column_stack((x-r*tz*np.sin(angles), jy+r*np.cos(angles),
                                      level+r*tx*np.sin(angles))))
    faces=[face for i in range(len(rings)-1) for face in bridge(i*n,(i+1)*n,n)]
    faces += [tuple(reversed(range(n))),tuple(range((len(rings)-1)*n,len(rings)*n))]
    yield Part('Flexible corrugated power conduit','hardware',np.vstack(rings),faces,
               smooth=[True]*(len(faces)-2)+[False,False])
    yield turned('Roof entry bushing','gasket',(begin,jy,1.207),Z,
                 [(0,.013),(.003,.016),(.007,.016),(.009,.012)],20)
    for x in (.420,.560):
        # The saddle wraps over the top half of the flex and is clinched into the hood at both feet.
        inner,outer = .0102,.0123
        saddle = [(-.021,z-.014),(-.021,z-.010),(-outer,z-.010)]
        saddle += [(outer*math.cos(t),z+outer*math.sin(t)) for t in np.linspace(math.pi,0,15)]
        saddle += [(outer,z-.010),(.021,z-.010),(.021,z-.014),(.010,z-.014),(.010,z)]
        saddle += [(inner*math.cos(t),z+inner*math.sin(t)) for t in np.linspace(.12, math.pi-.12,13)]
        saddle += [(-.010,z),(-.010,z-.014)]
        yield pressing('Conduit formed saddle','bracket',saddle,(x,jy,0),Y,Z,.010,.0004)


def collect_geometry():
    """Deterministic metre-space design, also measurable with plain Python and NumPy."""
    return [*casework(), *perimeter(), *optical_stack(), *service_hardware(), *back_mounts(), *electrical_entry()]


def mesh_batches():
    """Project tiled surfaces and preserve the artwork registration in the mesh's actual float precision."""
    tiles = {'steel':.63,'bracket':.50,'hardware':.35,'gasket':.20}
    buckets = {}
    for part in collect_geometry():
        vertices, polygons, loop_uvs, smooth = buckets.setdefault(part.material, ([],[],[],[]))
        offset = len(vertices)
        vertices.extend(part.vertices.tolist())
        for i, face in enumerate(part.faces):
            points = part.vertices[list(face)]
            local = points-points[0]
            area_vector = np.cross(local, np.roll(local,-1,axis=0)).sum(axis=0)
            # Half the magnitude of Newell's vector is the area of these planar mesh faces.
            if np.linalg.norm(area_vector)*.5 <= 1e-11:
                continue
            if part.uvs is None:
                axis = np.argmax(np.abs(area_vector))
                dims = ((1,2),(0,2),(0,1))[axis]
                uv = points[:,dims].copy()/tiles.get(part.material,1.)
                uv[:,0] *= np.sign(area_vector[axis])*(-1 if axis==1 else 1)
            else:
                uv = np.asarray(part.uvs[i])
            uv = uv.astype(np.float32)
            relative_uv = uv.astype(np.float64) - uv[0]
            cross_uv = (relative_uv[:,0] * np.roll(relative_uv[:,1], -1)
                        - relative_uv[:,1] * np.roll(relative_uv[:,0], -1))
            if not np.isfinite(uv).all() or abs(cross_uv.sum()) < 1e-15:
                raise ValueError(f'{part.name}, face {i}: invalid UVs')
            polygons.append(tuple(offset+j for j in face))
            loop_uvs.extend(uv.tolist())
            smooth.append(part.smooth[i] if part.smooth else False)
    return buckets


def build_geometry(materials):
    """Batch static pieces by material. Glass, poster and each lamp stay independent."""
    import bpy

    root = bpy.data.objects.new(ASSET, None)
    bpy.context.collection.objects.link(root)
    objects = []
    for key,(vertices,faces,uvs,smooth) in mesh_batches().items():
        material = materials[key]
        mesh = bpy.data.meshes.new('C09 '+key)
        mesh.from_pydata(vertices, [], faces)
        if mesh.validate(verbose=True):
            raise ValueError(f'Blender repaired invalid geometry in C09 {key}')
        mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', np.asarray(uvs,dtype=np.float32).ravel())
        mesh.polygons.foreach_set('use_smooth', np.asarray(smooth,dtype=np.bool_))
        mesh.materials.append(material)
        mesh.update()
        obj = bpy.data.objects.new('C09 '+key, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = root
        objects.append(obj)
    bpy.context.view_layer.update()
    return objects


def make_material(key, color, roughness, metallic=0.0):
    import bpy

    mat = bpy.data.materials.new('C09_' + key)
    mat.use_backface_culling = True
    tree = mat.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new('ShaderNodeBsdfPrincipled')
    shader.inputs['Base Color'].default_value = (*color, 1.0)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    output.location = (320, 0)
    tree.links.new(shader.outputs['BSDF'], output.inputs['Surface'])
    return mat, shader


def texture_inputs(shader, family, channels, normal_strength=1.0):
    import bpy

    tree = shader.id_data
    sockets = {'basecolor': 'Base Color', 'metallic': 'Metallic', 'roughness': 'Roughness',
               'emission': 'Emission Color', 'alpha': 'Alpha', 'normal': 'Normal'}
    for row, channel in enumerate(channels):
        path = TEXTURES / f'{family}_{channel}.png'
        image = bpy.data.images.load(str(path), check_existing=True)
        image.colorspace_settings.name = 'sRGB' if channel in ('basecolor', 'emission') else 'Non-Color'
        if not image.packed_file:
            image.pack()
        node = tree.nodes.new('ShaderNodeTexImage')
        node.label = path.stem
        node.image = image
        node.extension = 'REPEAT' if family == 'steel' else 'EXTEND'
        node.location = (-680, 180 - 285 * row)
        output = node.outputs['Color']
        if channel == 'normal':
            normal = tree.nodes.new('ShaderNodeNormalMap')
            normal.space = 'TANGENT'
            normal.uv_map = 'UVMap'
            normal.location = (-320, node.location.y)
            normal.inputs['Strength'].default_value = normal_strength
            tree.links.new(output, normal.inputs['Color'])
            output = normal.outputs['Normal']
        tree.links.new(output, shader.inputs[sockets[channel]])


def key_ballast(shader):
    """One ailing ballast drives both the tube and the transmitted light on the paper."""
    from bpy_extras.anim_utils import action_get_channelbag_for_slot

    power = shader.inputs['Emission Strength']
    # Three short brownouts in an otherwise steady four-second cycle.
    for frame, strength in ((0, 1.35), (31, .42), (33, 1.35), (37, .88),
                            (38, 1.35), (75, .56), (77, 1.35), (96, 1.35)):
        power.default_value = strength
        power.keyframe_insert(data_path='default_value', frame=frame)
    animation = shader.id_data.animation_data
    channels = action_get_channelbag_for_slot(animation.action, animation.action_slot)
    for curve in channels.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = 'CONSTANT'


def build_materials():
    mats = {}
    for key in ('steel', 'bracket'):
        mats[key], shader = make_material(key, (.09, .10, .11), .54)
        texture_inputs(shader, 'steel', ('basecolor', 'metallic', 'roughness', 'normal'),
                       normal_strength=.85 if key == 'steel' else .62)
        if key == 'bracket':
            shader.inputs['Coat Weight'].default_value = .14

    # A brighter machined finish keeps the lock faces and bolt shoulders legible.
    mats['hardware'], shader = make_material('hardware', (.24, .233, .202), .48, .87)
    texture_inputs(shader, 'steel', ('roughness', 'normal'), normal_strength=.42)
    mats['gasket'], _ = make_material('gasket', (.012, .015, .014), .86)
    mats['backing'], _ = make_material('backing', (.038, .042, .037), .79, .28)
    mats['ceramic'], _ = make_material('ceramic', (.47, .45, .34), .35)

    mats['tube_dead'], _ = make_material('tube_dead', (.094, .101, .095), .58)
    mats['tube_lit'], shader = make_material('tube_lit', (.41, .44, .35), .32)
    shader.inputs['Emission Color'].default_value = (.91, 1.0, .78, 1)
    key_ballast(shader)

    mats['poster'], shader = make_material('poster', (1, 1, 1), .81)
    texture_inputs(shader, 'poster', ('basecolor', 'roughness', 'emission'))
    key_ballast(shader)

    mat, shader = make_material('glass', (.82, .89, .86), .18)
    shader.inputs['IOR'].default_value = 1.52
    shader.inputs['Specular IOR Level'].default_value = .5
    texture_inputs(shader, 'glass', ('basecolor', 'alpha', 'roughness', 'normal'), normal_strength=.8)
    if hasattr(mat, 'surface_render_method'):
        mat.surface_render_method = 'BLENDED'
    mats['glass'] = mat
    return mats


def report_geometry(vertices, triangles):
    coords = np.asarray(vertices, dtype=np.float32)
    low, high = coords.min(axis=0), coords.max(axis=0)
    for label, lo, hi in [('Blender', low, high),
                          ('Godot', (low[0], low[2], -high[1]), (high[0], high[2], -low[1]))]:
        print(f'{label} XYZ min ({lo[0]:.5f}, {lo[1]:.5f}, {lo[2]:.5f}), '
              f'max ({hi[0]:.5f}, {hi[1]:.5f}, {hi[2]:.5f}) m')
    print(f'{triangles:,} triangles')
    if not np.allclose(high-low, (2.40, .22, 1.25), atol=.03, rtol=0):
        raise ValueError(f'C09 overall dimensions out of tolerance: {high-low}')
    if abs(low[2]) > .005 or abs(high[1] - .11) > .001:
        raise ValueError(f'C09 floor or wall datum out of tolerance: {low[2]}, {high[1]}')
    if not 15_000 <= triangles <= 42_000:
        raise ValueError(f'C09 triangle budget exceeded: {triangles}')


def verify_export(path):
    """Validate the glass PNG, packed images and animated materials in the staged GLB."""
    with path.open('rb') as stream:
        magic, version, length, json_length, chunk = struct.unpack('<4sIII4s', stream.read(20))
        if (magic, version, length, chunk) != (b'glTF', 2, path.stat().st_size, b'JSON'):
            raise ValueError(f'Invalid GLB header: {path}')
        gltf = json.loads(stream.read(json_length))
        bin_size, bin_type = struct.unpack('<I4s', stream.read(8))
        bin_start = stream.tell()
        if bin_type != b'BIN\0' or bin_start + bin_size != length:
            raise ValueError('Missing or truncated GLB binary chunk')
    materials = gltf['materials']
    names = {mat['name']: i for i, mat in enumerate(materials)}
    glass = materials[names['C09_glass']]
    if glass.get('alphaMode') != 'BLEND' or 'baseColorTexture' not in glass['pbrMetallicRoughness']:
        raise ValueError('The exported glass needs an alpha-blended colour texture')
    if 'emissiveTexture' not in materials[names['C09_poster']]:
        raise ValueError('Missing transmitted light on the printed insert')
    if not gltf.get('images') or any('bufferView' not in im for im in gltf['images']):
        raise ValueError('All material images must be embedded in the GLB')
    color_index = glass['pbrMetallicRoughness']['baseColorTexture']['index']
    image = gltf['images'][gltf['textures'][color_index]['source']]
    view = gltf['bufferViews'][image['bufferView']]
    with path.open('rb') as stream:
        stream.seek(bin_start + view.get('byteOffset', 0))
        header = stream.read(26)
    # IHDR colour type 6 carries RGB and alpha. This distinguishes an embedded
    # cracked pane from a material marked BLEND whose texture lost the mask.
    if (header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR'
            or struct.unpack('>II', header[16:24]) != (2048, 1024) or header[25] != 6):
        raise ValueError('Expected a 2048 x 1024 RGBA PNG on the glass')
    clip = next((a for a in gltf.get('animations', []) if a['name'] == 'C09_Ballast_Loop'), {})
    pointers = [c['target'].get('extensions', {}).get('KHR_animation_pointer', {}).get('pointer', '')
                for c in clip.get('channels', [])]
    for mat in ('C09_tube_lit', 'C09_poster'):
        prefix = f'/materials/{names[mat]}/'
        if not any(p.startswith(prefix) and p.endswith(('emissiveStrength', 'emissiveFactor')) for p in pointers):
            raise ValueError(f'Ballast flicker did not export for {mat}')


def build():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'C09_Ballast_Loop'
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 0, 96
    objects = build_geometry(build_materials())
    scene.frame_set(0)
    vertices, triangles = [], 0
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        vertices.extend(tuple(obj.matrix_world @ v.co) for v in mesh.vertices)
    report_geometry(vertices, triangles)

    GLB.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=GLB.parent, prefix='.c09-export-') as staging:
        out_path = Path(staging) / GLB.name
        result = bpy.ops.export_scene.gltf(
            filepath=str(out_path), export_format='GLB', export_apply=True, export_yup=True,
            export_materials='EXPORT', export_image_format='AUTO', export_animations=True,
            export_animation_mode='SCENE', export_pointer_animation=True, export_frame_step=1,
            export_anim_scene_split_object=False, export_sampling_interpolation_fallback='STEP')
        if 'FINISHED' not in result:
            raise RuntimeError(f'C09 glTF export failed: {result}')
        verify_export(out_path)
        out_path.replace(GLB)
    print(f'Exported {GLB} ({GLB.stat().st_size:,} bytes)')


if __name__ == '__main__':
    if '--check-geometry' in sys.argv:
        batches = mesh_batches()
        vertices = [v for verts, _, _, _ in batches.values() for v in verts]
        triangles = sum(len(f)-2 for _, faces, _, _ in batches.values() for f in faces)
        report_geometry(vertices, triangles)
    else:
        build()

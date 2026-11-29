"""Build the B2 lead car in Blender 5.2.1. All dimensions are in metres.

Run gen_textures_C06_metro_train_head.py with system Python first. Then run
this file with Blender's --background --python-exit-code 1 --python.
The exposed cab is at +Y. The flat gangway interface is at -Y.
"""
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np


ASSET = "C06_metro_train_head"
HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "textures" / ASSET
GLB = HERE.parents[1] / "godot" / "assets" / "b2_props" / "blender" / (ASSET + ".glb")
EAVE = [(1.414, 2.66), (1.395, 2.74), (1.335, 2.80), (1.16, 2.86),
        (.82, 2.93), (.42, 2.968), (0., 2.98)]
SIDE_HOLES = [(-3.50, -2.60, 1.69, 2.57), (-2.34, -1.44, 1.69, 2.57),
              (-1.18, -.28, 1.69, 2.57), (.16, 1.54, .84, 2.63),
              (2.325, 2.995, 1.665, 2.61)]


def principled_material(key):
    material = bpy.data.materials.new("C06 / " + key)
    tree = material.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new('ShaderNodeBsdfPrincipled')
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    output.location = (460, 0)
    tree.links.new(shader.outputs['BSDF'], output.inputs['Surface'])
    return material, shader


def create_materials():
    materials = {}
    channels = {"albedo": "Base Color", "metallic": "Metallic", "roughness": "Roughness",
                "alpha": "Alpha", "emission": "Emission Color", "normal": "Normal"}
    for key in ("steel", "stripe", "roof", "gear", "glass", "sign", "runoff", "optic"):
        material, shader = principled_material(key)
        tree = material.node_tree
        shader.location = (120, 0)
        material.use_backface_culling = True
        for index, (channel, socket) in enumerate(channels.items()):
            if channel == "alpha" and key not in ("glass", "runoff"):
                continue
            if channel == "emission" and key != "sign":
                continue
            path = TEXTURES / f"{key}_{channel}.png"
            img = bpy.data.images.load(str(path), check_existing=True)
            img.colorspace_settings.name = 'sRGB' if channel in ("albedo", "emission") else 'Non-Color'
            img.pack()
            tex = tree.nodes.new('ShaderNodeTexImage')
            tex.label = f"{key} {channel}"
            tex.image = img
            tex.location = (-640, 340 - index * 245)
            tex.extension = 'EXTEND' if key in ("glass", "sign", "runoff", "optic") else 'REPEAT'
            output = tex.outputs['Color']
            if channel == "normal":
                normal = tree.nodes.new('ShaderNodeNormalMap')
                normal.space = 'TANGENT'
                normal.location = (-200, -460)
                tree.links.new(output, normal.inputs['Color'])
                output = normal.outputs['Normal']
            tree.links.new(output, shader.inputs[socket])
        if key in ("glass", "runoff") and hasattr(material, 'surface_render_method'):
            material.surface_render_method = 'BLENDED'
        if key == "glass":
            shader.inputs['Roughness'].default_value = .09
            shader.inputs['IOR'].default_value = 1.50
        if key == "optic":
            shader.inputs['Coat Weight'].default_value = .38
        if key == "sign":
            shader.inputs['Emission Strength'].default_value = .48
        materials[key] = material

    # Small fittings share constant finishes. These values are in scene-linear space.
    for key, color, metal, rough in (
        ("rubber", (.018, .020, .022), 0., .71),
        ("trim", (.47, .49, .50), .95, .27),
        ("recess", (.010, .013, .016), .16, .76),
        ("lens", (.17, .205, .215), .23, .14),
        ("ceramic", (.29, .285, .23), .04, .34),
    ):
        material, shader = principled_material(key)
        shader.inputs['Base Color'].default_value = (*color, 1.)
        shader.inputs['Metallic'].default_value = metal
        shader.inputs['Roughness'].default_value = rough
        material.diffuse_color = (*color, 1.)
        if key == "lens":
            shader.inputs['Coat Weight'].default_value = .55
        materials[key] = material
    return materials


# Build disconnected parts into named whole assemblies to keep the scene tree and
# material draw calls small. Face-corner UVs survive seams and differing finishes.
class Assembly:
    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.materials = []
        self.uvs = []
        self.smooth = []

    def mesh_object(self, library):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        slots = list(dict.fromkeys(self.materials))
        for key in slots:
            mesh.materials.append(library[key])
        mesh.polygons.foreach_set('material_index', [slots.index(key) for key in self.materials])
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        uv = mesh.uv_layers.new(name="Car UV")
        uv.uv.foreach_set('vector', np.asarray(self.uvs, dtype=np.float32).ravel())
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


assemblies = {}
active = None


def group(name):
    global active
    if name not in assemblies:
        assemblies[name] = Assembly(name)
    active = assemblies[name]


def poly(name, verts, faces, mat='steel', smooth=False, face_uvs=None):
    """Append geometry; material/shading may be specified per polygon."""
    points = np.asarray(verts, dtype=float)
    start = len(active.vertices)
    active.vertices.extend(map(tuple, points))
    for index, face in enumerate(faces):
        indices = list(face)
        corners = points[indices]
        # Area vector also works on a rounded n-gon whose first three corners
        # are nearly collinear. Subtract the first point for numerical stability.
        relative = corners - corners[0]
        normal = np.cross(relative, np.roll(relative, -1, axis=0)).sum(axis=0)
        if not np.all(np.isfinite(normal)) or np.linalg.norm(normal) < 1e-12:
            raise ValueError(f"Degenerate face in {name}, face {index}")
        key = mat if isinstance(mat, str) else mat[index]
        coordinates = face_uvs[index] if face_uvs is not None else None
        if coordinates is None:
            axis = int(np.argmax(np.abs(normal)))
            sign = 1 if normal[axis] > 0 else -1
            if axis == 0:     # flanks: brush strokes run along the carriage
                u, v = sign * corners[:, 1], corners[:, 2]
            elif axis == 1:   # end faces: lettering reads from outside
                u, v = -sign * corners[:, 0], corners[:, 2]
            else:             # roof: longitudinal ribs follow U
                u, v = corners[:, 1], -sign * corners[:, 0]
            pitch = {"roof": 2.20, "gear": .82}.get(key, 1.65)
            coordinates = np.column_stack((u / pitch, v / pitch))
        active.uvs.extend(coordinates)
        active.materials.append(key)
        active.smooth.append(bool(smooth if isinstance(smooth, (bool, np.bool_)) else smooth[index]))
        active.faces.append(tuple(start + i for i in indices))


def chamfer_template():
    """One BMesh bevel supplies true planar chamfers for all structural castings."""
    bm = bmesh.new()
    try:
        bmesh.ops.create_cube(bm, size=2.)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=.25, segments=1,
                        affect='EDGES', clamp_overlap=True)
        bm.verts.index_update()
        return (np.array([tuple(v.co) for v in bm.verts]),
                [tuple(v.index for v in f.verts) for f in bm.faces])
    finally:
        bm.free()


CUBE = np.array([(-1,-1,-1), (1,-1,-1), (1,1,-1), (-1,1,-1),
                 (-1,-1,1), (1,-1,1), (1,1,1), (-1,1,1)], dtype=float)
CUBE_FACES = [(3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
chamfer = None


def box(name, center, size, mat='steel', bevel=0.0):
    half = np.array(size) * .5
    if min(half) <= 0:
        raise ValueError(f"Invalid size for {name}")
    if bevel > 0:
        points, faces = chamfer
        signs = np.sign(points)
        # Preserve a metric bevel width on an elongated member.
        vertices = signs * half + (points - signs) * (min(bevel, min(half)*.9) / .25)
    else:
        vertices, faces = CUBE * half, CUBE_FACES
    poly(name, vertices + center, faces, mat)


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v)


def cylindrical(name, a, b, outer, inner, mat, sides):
    a, b = np.asarray(a), np.asarray(b)
    axis = unit(b - a)
    seed = (0, 0, 1) if abs(axis[2]) < .85 else (0, 1, 0)
    across = unit(np.cross(axis, seed))
    up = np.cross(axis, across)
    rays = np.array([across * math.cos(math.tau * i / sides) +
                     up * math.sin(math.tau * i / sides) for i in range(sides)])
    verts = [*(a + outer * rays), *(b + outer * rays)]
    faces, shading = [], []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, j, sides+j, sides+i))
        shading.append(sides >= 8)
    if inner:
        verts.extend(a + inner * rays)
        verts.extend(b + inner * rays)
        for i in range(sides):
            j = (i + 1) % sides
            faces.extend([(2*sides+j, 2*sides+i, 3*sides+i, 3*sides+j),
                          (j, i, 2*sides+i, 2*sides+j),
                          (sides+i, sides+j, 3*sides+j, 3*sides+i)])
            shading.extend([True, False, False])
    else:
        faces.extend([tuple(reversed(range(sides))), tuple(range(sides, 2*sides))])
        shading.extend([False, False])
    poly(name, verts, faces, mat, shading)


def rod(name, a, b, radius, mat='gear', sides=8):
    cylindrical(name, a, b, radius, 0, mat, sides)


def ring(name, a, b, outer, inner, mat='steel', sides=16):
    cylindrical(name, a, b, outer, inner, mat, sides)


def round_loop(width, height, radius, steps):
    x, y = width / 2, height / 2
    if radius <= 0:
        return np.array([(x,y), (-x,y), (-x,-y), (x,-y)])
    r = min(radius, x * .999, y * .999)
    points = []
    for corner, (sx, sy) in enumerate(((1,1), (-1,1), (-1,-1), (1,-1))):
        for i in range(steps + 1):
            angle = (corner + i / steps) * math.pi / 2
            points.append((sx * (x-r) + r * math.cos(angle),
                           sy * (y-r) + r * math.sin(angle)))
    return np.asarray(points)


def basis_points(center, u, v, points, offset):
    u, v = unit(u), unit(v)
    return (np.asarray(center) + points[:, :1] * u + points[:, 1:] * v
            + offset * unit(np.cross(u, v)))


def panel(name, center, u, v, width, height, radius, depth, mat='steel', uv='tile', steps=3):
    shape = round_loop(width, height, radius, steps)
    outer = basis_points(center, u, v, shape, depth * .5)
    n = len(shape)
    artwork = None
    if uv != 'tile':
        screen = shape / (width, height) + .5
        if uv == 'mirror':
            screen[:, 0] = 1. - screen[:, 0]
        elif uv == 'crop':
            screen = .16 + screen * .68
        elif uv != 'face':
            raise ValueError(f"Unknown UV mapping {uv} on {name}")
        artwork = screen
    if mat in ("glass", "runoff"):
        # Single optical interface; the physical channel is supplied by the gasket.
        poly(name, outer, [tuple(range(n))], mat, face_uvs=[artwork])
        return
    inner = basis_points(center, u, v, shape, -depth * .5)
    faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
    faces.extend(((i+1)%n, i, n+i, n+(i+1)%n) for i in range(n))
    keys = [mat] + [("gear" if mat == "sign" else mat)] * (n+1)
    poly(name, [*outer, *inner], faces, keys, [False, False]+[True]*n,
         [artwork] + [None] * (n+1))


def frame(name, center, u, v, width, height, radius, border, depth, mat='gear', steps=3):
    outer = round_loop(width, height, radius, steps)
    inner = round_loop(width-2*border, height-2*border,
                       max(.0005, radius-border) if radius > 0 else 0., steps)
    verts = np.concatenate([basis_points(center, u, v, loop, offset) for loop, offset in
                            ((outer, depth/2), (inner, depth/2),
                             (outer, -depth/2), (inner, -depth/2))])
    n = len(outer)
    faces = []
    for i in range(n):
        j = (i+1) % n
        faces.extend([(i,j,n+j,n+i), (2*n+j,2*n+i,3*n+i,3*n+j),
                      (j,i,2*n+i,2*n+j), (n+i,n+j,3*n+j,3*n+i)])
    poly(name, verts, faces, mat, [False, False, True, True]*n)


def detail_carbody():
    tail, cab = -3.75, 3.38
    group("Carbody / pierced side sheets and roof")
    for side in (-1, 1):
        # Cut the wall at each aperture. The stampings have an inner return
        # and rubber channel, with the panes set behind the stainless skin.
        def sheet(y0, y1, z0, z1):
            points = [(side*1.414,y0,z0), (side*1.414,y1,z0),
                      (side*1.414,y1,z1), (side*1.414,y0,z1)]
            poly("Waistside sheet", points, [(0,1,2,3) if side > 0 else (3,2,1,0)])

        cursor = tail
        for y0, y1, z0, z1 in SIDE_HOLES:
            sheet(cursor, y0, .82, 2.66)
            sheet(y0, y1, .82, z0)
            sheet(y0, y1, z1, 2.66)
            cursor = y1
        sheet(cursor, cab, .82, 2.66)

        # Roof barrel and rolled lower corner follow the nose section exactly.
        contour = [(1.30, .72), (1.414, .82)]
        for section in (contour, EAVE):
            points = [(side*x,y,z) for y in (tail,cab) for x,z in section]
            n = len(section)
            faces = [(j,n+j,n+j+1,j+1) for j in range(n-1)]
            poly("Rolled body section", points,
                 faces if side > 0 else [f[::-1] for f in faces],
                 "roof" if section is EAVE else "steel", smooth=True)
    box("Insulated steel floor", (0,(tail+cab)/2,.754), (2.60,cab-tail,.068), "gear")

    group("Carbody / fluted beltlines, seams and drip mouldings")
    for side in (-1, 1):
        u, v = (0,side,0), (0,0,1)
        for a, b in ((tail,.16), (1.54,cab)):
            strip = [(side*1.415,a,1.38), (side*1.415,b,1.38),
                     (side*1.415,b,1.615), (side*1.415,a,1.615)]
            poly("Painted transit stripe", strip, [(0,1,2,3) if side>0 else (3,2,1,0)], "stripe")
            for z in (1.372,1.620):
                box("Rolled edge of livery belt", (side*1.419,(a+b)/2,z),
                    (.011,b-a,.011), "steel", .003)
            # Each flute has a rising shoulder, broad highlight and undercut.
            # Width reaches X=±1.450 at the crest, never at an invisible datum.
            for z in (.963, 1.046, 1.129, 1.212, 1.295):
                section = [(1.4148,z-.033), (1.423,z-.026), (1.448,z-.013),
                           (1.450,z+.005), (1.441,z+.018), (1.417,z+.031), (1.4148,z+.033)]
                points = [(side*x,y,h) for y in (a,b) for x,h in section]
                n = len(section)
                faces = [(j,n+j,n+j+1,j+1) for j in range(n-1)]
                # The curled edge caps remain visible inside the doorway reveal.
                faces.extend([tuple(range(n)),tuple(reversed(range(n,2*n)))])
                poly("Rolled stainless flute", points, faces if side>0 else [f[::-1] for f in faces],
                     "steel", [True]*(n-1)+[False,False])
        for y in (-3.60, -2.48, -1.31, -.13, 1.76, 3.15):
            # Fine joints fade into the pressed flutes below the livery.
            box("Waistside panel joint", (side*1.415,y,2.123), (.002,.004,1.002), "gear")
            for z in (.87,1.653,2.628):
                rod("Flush fastener", (side*1.414,y+.025,z), (side*1.420,y+.025,z),
                    .009, "steel", 6)
        box("Eave drip edge", (side*1.409,(tail+cab)/2,2.667),
            (.026,cab-tail,.025), "trim", .006)
        for i, (y0, y1, sill, _) in enumerate(SIDE_HOLES):
            if i == 3:
                continue
            # Gasket runoff breaks the clean stainless just below the sill.
            for j, edge in enumerate((y0+.09, y1-.10)):
                width = (.075,.105,.126)[(i+j+(side+1)//2)%3]
                height = (.138,.190,.232,.163)[(2*i+j+(side+1)//2)%4]
                # Bring deposit forward across the livery; stop at its steel lower bead.
                panel("Gasket rust trail", (side*1.4205,edge,sill-height/2-.010),
                      u, v, width, height, 0, .0002, "runoff", uv="face" if (i+j)%2 else "mirror")

    group("Carbody / roof ribs and standing seams")
    def crown(x):
        profile = list(reversed(EAVE))
        return float(np.interp(abs(x), [p[0] for p in profile], [p[1] for p in profile]))

    for i in range(-11,12):
        x = i * .099
        # Swaged ends sink flush at each end of the pressed roof panel.
        xs = (-.021,-.013,-.006,.006,.013,.021)
        heights = (.0008,.0065,.012,.012,.0065,.0008)
        for y0, y1 in ((-3.56,-1.56),(-1.53,1.99),(2.02,3.08)):
            pts = [(x+dx,y,crown(x+dx)+h*scale) for y,scale in
                   ((y0,.1),(y0+.045,1.),(y1-.045,1.),(y1,.1)) for dx,h in zip(xs,heights)]
            faces = [(k*6+j,k*6+j+1,(k+1)*6+j+1,(k+1)*6+j)
                     for k in range(3) for j in range(5)]
            poly("Swaged longitudinal roof rib",pts,faces,"roof",True)
    arc = [(-x,z) for x,z in EAVE[:-1]] + list(reversed(EAVE))
    for y in (-3.59,-1.545,2.005,3.12):
        pts = [(x,y+dy,z+lift) for dy,lift in ((-.013,.001),(0,.014),(.013,.001))
               for x,z in arc]
        n = len(arc)
        faces = [(k*n+j,k*n+j+1,(k+1)*n+j+1,(k+1)*n+j) for k in (0,1) for j in range(n-1)]
        poly("Transverse standing seam",pts,faces,"steel",True)


def detail_bulkhead():
    group("Rear / coupling face and recessed gangway")
    u, v = (1,0,0), (0,0,1)
    # Reveal around the gangway. The face flange and bellows rim terminate
    # together on the mating plane, with the storm door set back inside it.
    def back_sheet(points, y=-3.710, mat="steel"):
        poly("End wall presswork", [(x,y,z) for x,z in points], [tuple(range(len(points)))], mat)

    # Fold the outer edge back onto the end sheet. The 40 mm return is
    # visible in silhouette and leaves the service fixings clear of the mating plane.
    section = [(1.30,.72),(1.414,.82)] + EAVE
    outline = section + [(-x,z) for x,z in reversed(section[:-1])]
    inset = [(x*.976,1.8+(z-1.8)*.976) for x,z in outline]
    n = len(outline)
    pts = [(x,y,z) for loop,y in ((outline,-3.750),(inset,-3.750),(inset,-3.710))
           for x,z in loop]
    faces = [(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i)
             for k in (0,1) for i in range(n)]
    poly("Recessed end sheet perimeter flange",pts,faces,"steel")
    back_sheet([(-1.30,.72),(1.30,.72),(1.414,.82),(1.414,.87),(-1.414,.87),(-1.414,.82)])
    for side in (-1,1):
        points = [(.598,.87),(1.414,.87),(1.414,2.66),(1.395,2.74),
                  (1.335,2.80),(1.16,2.86),(.82,2.93),(.598,2.951)]
        xz = [(side*x,z) for x,z in points]
        back_sheet(xz if side > 0 else xz[::-1])
        for z in (1.30,2.33):
            box("Rear reinforcing strap", (side*.995,-3.720,z), (.665,.028,.042), "gear", .006)
        for z in (1.16,1.86,2.59):
            rod("Rear seam fixing", (side*1.25,-3.705,z), (side*1.25,-3.727,z), .019, "gear", 6)
    back_sheet([(-.598,2.70),(.598,2.70),(.598,2.951),(.42,2.968),(0,2.98),
                (-.42,2.968),(-.598,2.951)])
    cab_stamping("Gangway collar corner infill",(0,-3.711,1.785),u,v,
                 (1.204,1.838,.003),(1.122,1.763,.094),(0,0),.018,"steel")
    # Square sheet aperture is covered by a folded gangway collar. Folds
    # shrink and expand at successive axial stations; the bore stays open.
    stage = [(-3.750,1.202,1.837),(-3.731,1.202,1.837)]
    for k in range(5):
        y = -3.723+k*.054
        stage.extend([(y,1.103,1.740),(y+.021,1.176,1.811),(y+.031,1.176,1.811)])
    stage.append((-3.444,1.092,1.722))
    loops = [round_loop(w,h,.104,4) for _,w,h in stage]
    n = len(loops[0])
    pts = [(x,y,1.785+z) for (y,_,_),loop in zip(stage,loops) for x,z in loop]
    faces = [(k*n+j,(k+1)*n+j,(k+1)*n+(j+1)%n,k*n+(j+1)%n)
             for k in range(len(stage)-1) for j in range(n)]
    poly("Accordion diaphragm pleats",pts,faces,"rubber")
    frame("Gangway strike face", (0,-3.739,1.785), u,v,1.212,1.842,.105,.055,.022,"gear",steps=4)
    frame("Flexible gangway dust sleeve",(0,-3.592,1.785),u,v,
          1.278,1.910,.115,.040,.286,"recess",steps=4)
    # Outer wall to the pleats is open so their silhouette reads from behind.
    panel("Vestibule light trap",(0,-3.432,1.785),u,v,1.18,1.86,.022,.018,"recess")
    frame("Storm door frame",(0,-3.452,1.784),u,v,.952,1.625,.084,.040,.028,"steel")
    cab_stamping("Rear service door",(0,-3.467,1.778),u,v,
                 (.877,1.547,.056),(.429,.580,.072),(0,.277),.020,"gear")
    frame("Storm door glass seal",(0,-3.484,2.055),u,v,.470,.62,.084,.035,.020,"rubber")
    panel("Rear inset window",(0,-3.465,2.055),u,v,.438,.586,.071,.003,"glass",uv="crop")
    box("Gangway handle",( .313,-3.493,1.64),(.036,.042,.152),"trim",.008)
    for y in (-3.70,-3.65,-3.60,-3.55):
        box("Checker step", (0,y,.893),(.91,.033,.022),"gear",.004)


# Pierced sheet-metal stampings. Connecting corresponding rounded corners keeps
# the wall continuous around an off-centre window, including its inner reveal.
def cab_stamping(name, center, u, v, outer, opening, offset, depth, material, return_edge=False):
    outside = round_loop(*outer, steps=3)
    inside = round_loop(*opening, steps=3) + offset
    n = len(outside)
    verts = [*basis_points(center, u, v, outside, 0),
             *basis_points(center, u, v, inside, 0),
             *basis_points(center, u, v, inside, -depth)]
    if return_edge:
        verts.extend(basis_points(center, u, v, outside, -depth))
    faces = []
    for i in range(n):
        j = (i+1) % n
        faces.extend(((i, j, n+j, n+i), (n+i, n+j, 2*n+j, 2*n+i)))
        if return_edge:
            faces.append((i, 3*n+i, 3*n+j, j))
    poly(name, verts, faces, material)


def detail_sides():
    group("Side doors, windows and interior")
    vertical = (0, 0, 1)
    for side in (-1, 1):
        u = (0, side, 0)

        def at(x, y, z):
            return (side*x, y, z)

        # One continuous dark compartment closes the line of sight behind
        # the pierced sheets, including oblique views along the car.
        box("Passenger saloon lining", at(.881, -.32, 1.965), (.043, 6.69, 1.47), "recess")
        for name, height in (("Floor", 1.244), ("Headliner", 2.675)):
            box("Saloon " + name, at(1.108, -.32, height), (.472, 6.69, .05), "recess")
        for end_y in (-3.652, 3.013):
            box("Saloon closing jamb", at(1.108, end_y, 1.965), (.472, .022, 1.47), "recess")

        # Connected longitudinal bench. The contoured backs disappear below
        # the sill, with a lower rail fastened to the floor along the car.
        box("Longitudinal bench plinth", at(1.092, -1.99, 1.385),
            (.228, 3.21, .268), "recess", .021)
        contours = [(1.181,1.368), (1.208,1.465), (1.193,1.534),
                    (1.162,1.622), (1.139,1.745), (1.113,1.833),
                    (1.097,1.851), (1.075,1.834), (1.069,1.786)]
        across = (-.218, -.186, -.096, .096, .186, .218)
        for seat in range(7):
            seat_y = -3.363 + seat*.458
            tilt = (.009, -.004, .003, .012)[seat % 4]
            points = []
            for t in across:
                contour = abs(t) / .218
                for x, h in contours:
                    top = max(0., (h-1.52) / .331)
                    points.append(at(x + top * (.008*contour+tilt),
                                     seat_y+t, h - top*.038*contour**3))
            n = len(contours)
            faces = [(k*n+j,(k+1)*n+j,(k+1)*n+j+1,k*n+j+1)
                     for k in range(len(across)-1) for j in range(n-1)]
            faces.extend([tuple(range(n)), tuple(reversed(range((len(across)-1)*n,len(points))))])
            poly("Moulded bench squab", points, faces if side>0 else [f[::-1] for f in faces],
                 "rubber", [True]*(len(faces)-2)+[False, False])
        for pole_y in (-2.48, -1.32):
            rod("Cabin stanchion", at(1.034,pole_y,1.259), at(1.034,pole_y,2.657), .012, "rubber", 8)
        panel("Cab side seat back", at(1.063,2.548,1.655),u,vertical,
              .415,.685,.075,.104,"rubber")
        box("Cab seat pedestal", at(1.052,2.548,1.368), (.151,.229,.231), "recess", .018)

        windows = [(2.66, .67, (1.665+2.61)/2, 2.61-1.665)]
        windows.extend((y, .90, 2.13, .88) for y in (-.73, -1.89, -3.05))
        for index, (y, w, z, h) in enumerate(windows):
            tag = "Cab quarterlight" if index == 0 else "Passenger hopper %d" % index
            cab_stamping(tag + " corner infill", at(1.41475, y, z), u, vertical,
                         (w+.004, h+.004, .004), (w-.038, h-.038, .108), (0, 0), .017, "steel")
            frame(tag + " stainless lip", at(1.421, y, z), u, vertical,
                  w+.018, h+.018, .132, .025, .016, "trim", steps=2)
            frame(tag + " glazing rubber", at(1.407, y, z), u, vertical,
                  w-.022, h-.022, .115, .049, .041, "rubber")
            mapping = "mirror" if (side, index) == (1, 2) else "crop"
            panel(tag + " laminated pane", at(1.396, y, z), u, vertical,
                  w-.093, h-.093, .078, .003, "glass", uv=mapping)
            if index:
                rail_z = z+h*.19
                box(tag + " hopper rail shadow", at(1.409, y, rail_z),
                    (.026, w-.093, .035), "rubber")
                box(tag + " hopper rail", at(1.427, y, rail_z+.006),
                    (.014, w-.09, .019), "trim")
                box(tag + " pivot catch", at(1.415, y, z+h*.438),
                    (.025, .088, .026), "gear", .004)

        # Inset sliding leaves have actual window apertures in their steel.
        y, z = .85, (.84+2.63)/2
        w, h = 1.38, 2.63-.84
        cab_stamping("Vestibule doorway presswork", at(1.41475, y, z), u, vertical,
                     (w+.007, h+.007, .005), (w-.062, h-.06, .101), (0, 0), .029, "steel")
        frame("Recessed door pocket", at(1.397, y, z), u, vertical,
              w-.025, h-.03, .122, .051, .069, "gear")
        leaf_w, leaf_h = .626, h-.115
        for j in (-1, 1):
            leaf_y, win_z = y+j*.314, z+.375
            cab_stamping("Sliding leaf", at(1.381, leaf_y, z), u, vertical,
                         (leaf_w, leaf_h, .045), (.421, .785, .095), (0, .375), .032, "steel", return_edge=True)
            frame("Sliding leaf window seal", at(1.382, leaf_y, win_z), u, vertical,
                  .446, .81, .106, .044, .026, "rubber")
            panel("Door drop glass", at(1.375, leaf_y, win_z), u, vertical,
                  .382, .746, .076, .003, "glass", uv="crop")
            box("Door meeting stile", at(1.387, leaf_y-j*(leaf_w/2-.008), z),
                (.026, .019, leaf_h-.045), "rubber")
        for dz, depth, mat in ((-.006, .055, "gear"), (.012, .047, "trim")):
            box("Door threshold extrusion", at(1.409, y, .854+dz), (depth, 1.27, .015), mat, .002)
        for direction in (-1, 1):
            rod("Door emergency release mounting", at(1.415, y+direction*.654, 1.48),
                at(1.435, y+direction*.654, 1.48), .020, "trim", 10)
        # Small louvred cab ventilation hatch between vestibule and quarterlight.
        panel("Cab vent raised rim", at(1.422, 1.963, 2.45), u, vertical,
              .201, .246, .020, .022, "steel")
        panel("Cab vent dark well", at(1.435, 1.963, 2.45), u, vertical,
              .164, .204, .010, .004, "recess")
        for row in range(6):
            box("Cab vent punched slat", at(1.441, 1.963, 2.37+row*.029),
                (.011, .152, .012), "gear")


def detail_cab():
    group("Cab face, coupler and pilot")
    u, v = (-1, 0, 0), (0, 0, 1)
    yface = 3.53
    rear = [(1.30,.72),(1.414,.82),(1.414,2.66),(1.395,2.74),(1.335,2.80),
            (1.16,2.86),(.82,2.93),(.42,2.968),(0,2.98)]
    front = [(1.265,.72),(1.339,.82),(1.339,2.66),(1.317,2.732),(1.262,2.777),
             (1.097,2.84),(.775,2.91),(.397,2.946),(0,2.956)]

    def patch(name, points, mat):
        signed_area = sum(p[0]*q[1] - p[1]*q[0] for p, q in zip(points, points[1:]+points[:1]))
        indices = tuple(range(len(points)))
        poly(name, [(x,yface,z) for x,z in points],
             [indices[::-1] if signed_area > 0 else indices], mat)

    for s in (-1, 1):
        for i in range(len(rear)-1):
            ax, az = rear[i]
            bx, bz = rear[i+1]
            fx, fz = front[i]
            gx, gz = front[i+1]
            verts = [(s*ax,3.38,az),(s*fx,yface,fz),(s*gx,yface,gz),(s*bx,3.38,bz)]
            face = (0,1,2,3) if s==1 else (3,2,1,0)
            poly("Pressed cab cheek" if i<2 else "Curved upper cab brow", verts, [face], "steel")
        stripe = [(s*1.416,3.38,1.38),(s*1.341,yface,1.38),
                  (s*1.341,yface,1.615),(s*1.416,3.38,1.615)]
        poly("Cab cheek livery", stripe, [(0,1,2,3) if s==1 else (3,2,1,0)], "stripe")
        brow = [(.46,2.57),(1.339,2.57),*front[2:7],(.46,2.94)]
        patch("Brow wing", [(s*x,z) for x,z in brow], "steel")

    patch("Upper brow bridge", [(-.46,2.895),(.46,2.895),(.46,2.94),
                                (.397,2.946),(0,2.956),(-.397,2.946),(-.46,2.94)], "steel")
    patch("Lower mask hem", [(-1.265,.72),(1.265,.72),(1.339,.82),(-1.339,.82)], "steel")
    poly("Nose return underside", [(-1.30,3.38,.72),(1.30,3.38,.72),
                                   (1.265,yface,.72),(-1.265,yface,.72)], [(3,2,1,0)], "gear")

    sign_z = (2.895+2.57)/2
    cab_stamping("Destination crown aperture", (0,yface,sign_z), u,v,
                 (.92,.325,.003),(.782,.258,.031),(0,0),.034,"steel")
    frame("Destination box lip", (0,3.533,sign_z),u,v,.826,.293,.046,.034,.025,"gear")
    panel("Backlit route roll", (0,3.508,sign_z),u,v,.77,.253,.021,.005,"sign",uv="face")

    # A steel arch with a deep rubber stop around the inset emergency door.
    door_z = (.82+2.57)/2
    cab_stamping("Emergency doorway portal", (0,yface,door_z),u,v,
                 (.88,1.75,.003),(.69,1.66,.056),(0,0),.092,"steel")
    frame("Emergency door rubber stop",(0,3.475,door_z),u,v,.708,1.682,.061,.032,.039,"rubber")
    cab_stamping("Emergency escape door leaf",(0,3.458,door_z),u,v,
                 (.65,1.633,.029),(.460,.642,.084),(0,.400),.029,"steel",return_edge=True)
    frame("Emergency door glass seal",(0,3.462,door_z+.400),u,v,
          .478,.66,.09,.031,.027,"rubber")
    panel("Emergency door lite",(0,3.455,door_z+.400),u,v,
          .43,.62,.068,.003,"glass",uv="crop")
    box("Cab back bulkhead",(0,3.007,1.949),(2.74,.054,1.48),"recess")
    for height in (1.250,2.647):
        box("Cab horizontal liner",(0,3.210,height),(2.674,.428,.047),"recess")
    for side in (-1,1):
        box("Cab side liner",(side*1.311,3.255,1.946),(.037,.512,1.43),"recess")
        box("Emergency vestibule jamb",(side*.398,3.224,1.945),(.034,.446,1.42),"recess")
    panel("Door lower inspection stamp",(0,3.464,1.065),u,v,.299,.067,.021,.012,"gear")
    panel("Door inspection insert",(0,3.471,1.065),u,v,.273,.046,.014,.005,"steel")
    box("Door latch base",(.238,3.472,1.533),(.057,.035,.112),"gear",.008)
    rod("Door latch spindle",(.24,3.469,1.56),(.24,3.501,1.56),.022,"trim",10)
    rod("Door latch lever",(.24,3.5,1.56),(.139,3.510,1.568),.014,"gear",8)
    for i in range(3):
        box("Emergency sill tread",(0,3.531+i*.029,.829-i*.003),(.67,.023,.017),"trim",.003)

    for s in (-1,1):
        c = s*(1.339+.44)/2
        span = 1.339-.44
        tag = "Left" if s>0 else "Right"
        # The wide windscreen sits below the bare stainless brow. Front +Y is
        # outward; glass, desk and rear cab wall step back towards negative Y.
        wz = (1.615+2.57)/2
        cab_stamping(tag+" cab windshield presswork",(c,yface,wz),u,v,
                     (span,2.57-1.615,.003),(.806,.844,.104),(0,-.015),.044,"steel")
        frame(tag+" windshield lockstrip",(c,3.532,wz-.015),u,v,
              .837,.876,.119,.044,.035,"rubber")
        panel(tag+" driver's glass",(c,3.51,wz-.015),u,v,
              .776,.814,.084,.003,"glass", uv="face" if s>0 else "crop")
        profile = [(3.148,1.265),(3.420,1.265),(3.420,1.722),(3.429,1.738),
                   (3.419,1.762),(3.204,1.839),(3.161,1.837),(3.148,1.815)]
        verts = [(c+dx, y, z) for dx in (-.336,.336) for y,z in profile]
        n = len(profile)
        faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
        poly(tag+" raked console pedestal", verts, faces,
             ["recess","recess"] + ["rubber" if i in (3,4,5) else "recess" for i in range(n)])
        for dz, radius, angle in ((-.125,.047,1.63),(.023,.030,.93)):
            dial_x, dial_y, dial_z = c+s*dz, 3.299, 1.805
            rod(tag+" instrument bezel",(dial_x,dial_y-.003,dial_z-.005),
                (dial_x,dial_y+.001,dial_z+.008),radius,"rubber",16)
            rod(tag+" dark dial",(dial_x,dial_y+.001,dial_z+.007),
                (dial_x,dial_y+.002,dial_z+.010),radius*.84,"recess",16)
            rod(tag+" gauge needle",(dial_x,dial_y+.003,dial_z+.011),
                (dial_x+.68*radius*math.cos(angle),dial_y+.003+.61*radius*math.sin(angle),
                 dial_z+.011-.22*radius*math.sin(angle)),.0018,"ceramic",5)
        rod(tag+" brake handle",(c+s*.195,3.260,1.817),(c+s*.177,3.245,1.879),.009,"recess",8)
        rod(tag+" brake grip",(c+s*.177,3.245,1.879),(c+s*.145,3.245,1.879),.013,"rubber",8)
        # Two links, two spindles and a floating blade reproduce the parked
        # pantograph arrangement seen on both windscreens of the reference.
        mount, knee = (s*.965,3.56,2.535), (s*.681,3.581,2.071)
        rod(tag+" wiper motor boss",(mount[0],3.527,mount[2]),mount,.041,"gear",12)
        rod(tag+" wiper pivot cap",mount,(mount[0],3.575,mount[2]),.023,"trim",8)
        for dx in (-.017,.017):
            rod(tag+" wiper parallel arm",(mount[0]+dx,mount[1],mount[2]),
                (knee[0]+dx,knee[1],knee[2]),.009,"gear",8)
        rod(tag+" wiper carriage",(knee[0],3.534,knee[2]),(knee[0],3.59,knee[2]),.023,"trim",8)
        rod(tag+" wiper blade rail",(knee[0]-.004*s,3.538,1.831),
            (knee[0]+.009*s,3.538,2.305),.009,"gear",6)
        box(tag+" squeegee",(knee[0],3.522,2.068),(.014,.021,.471),"rubber")

        stripe_z = (1.615+1.38)/2
        box(tag+" front livery band",(c,3.518,stripe_z),(span,.024,.235),"stripe")
        for x in (c-.253,c+.253):
            rod("Cab fascia rail foot",(x,3.532,1.493),(x,3.565,1.493),.02,"gear",8)
        rod("Cab fascia rub rail",(c-.252,3.564,1.493),(c+.252,3.564,1.493),.012,"trim",8)
        patch("Lamp housing hem", [(s*.44,.82),(s*1.339,.82),(s*1.339,.91),(s*.44,.91)],"steel")
        lamp_z = (.91+1.38)/2
        cab_stamping(tag+" headlamp pressing",(c,yface,lamp_z),u,v,
                     (span,.47,.003),(.681,.311,.14),(0,0),.055,"steel")
        frame(tag+" headlamp aperture rubber",(c,3.505,lamp_z),u,v,
              .700,.331,.15,.025,.036,"rubber",steps=4)
        panel(tag+" headlamp pocket",(c,3.466,lamp_z),u,v,
              .71,.35,.151,.023,"gear",steps=4)
        for dx in (-.16,.16):
            x = c+dx
            ring("Chrome annular headlamp bezel",(x,3.477,lamp_z),(x,3.527,lamp_z),.133,.107,"trim",24)
            ring("Headlamp lens seal",(x,3.497,lamp_z),(x,3.519,lamp_z),.110,.097,"rubber",20)
            # The prismatic optic is projected across the domed lens, with
            # a small manufacturing clocking variation between sockets.
            rows = [(.099,3.502),(.083,3.512),(.054,3.523),(.026,3.527)]
            vertices = [(x+r*math.cos(i*math.tau/20), y, lamp_z+r*math.sin(i*math.tau/20))
                        for r,y in rows for i in range(20)]
            vertices.append((x,3.528,lamp_z))
            faces=[]
            for k in range(3):
                for i in range(20):
                    j=(i+1)%20
                    faces.append((k*20+i,(k+1)*20+i,(k+1)*20+j,k*20+j))
            faces.extend((60+i,80,60+(i+1)%20) for i in range(20))
            rotation = math.radians((1 if dx>0 else -1) * (5 if s>0 else 3))
            cs, sn = math.cos(rotation), math.sin(rotation)
            lens_uv = []
            for px, _, pz in vertices:
                horizontal, vertical = -(px-x)/.198, (pz-lamp_z)/.198
                if s<0 and dx<0:
                    horizontal = -horizontal
                lens_uv.append((.5+cs*horizontal-sn*vertical,.5+sn*horizontal+cs*vertical))
            poly("Fluted cold lens",vertices,faces,"optic",smooth=True,
                 face_uvs=[[lens_uv[i] for i in face] for face in faces])
            for slot in (-1,1):
                rod("Bezel retaining screw",(x+slot*.121,3.524,lamp_z),
                    (x+slot*.121,3.531,lamp_z),.009,"gear",6)

        # Door grab-irons and heavier outer collision/boarding rails.
        for x,z0,z1,body,reach,r in ((s*.391,1.235,1.875,3.53,3.614,.014),
                                      (s*1.281,.97,1.777,3.53,3.596,.018)):
            for zz in (z0,z1):
                rod("Grab iron stand-off washer",(x,body,zz),(x,body+.012,zz),r*1.92,"gear",10)
                rod("Grab iron bent return",(x,body+.01,zz),(x,reach-.012,zz),r,"trim",8)
                rod("Grab iron elbow",(x,reach-.012,zz),(x,reach,zz+(.014 if zz==z0 else -.014)),r,"trim",8)
            rod("Vertical grab iron",(x,reach,z0+.014),(x,reach,z1-.014),r,"trim",8)
        for zbolt in (.91,1.52,2.49):
            rod("Doorpost flush fixing",(s*.425,3.53,zbolt),(s*.425,3.538,zbolt),.010,"gear",6)
        rod("Brow corner lamp base",(s*1.133,3.526,2.595),(s*1.133,3.55,2.595),.030,"gear",12)
        rod("Unlit brow marker",(s*1.133,3.547,2.595),(s*1.133,3.558,2.595),.021,"lens",12)

    def bowed_beam(name, half_span, ends_y, crown_y, backset, bottom, top, mat):
        points=[]
        profile=[(-backset,bottom+.006),(-backset+.006,bottom),(-.006,bottom),(0,bottom+.006),
                 (0,top-.006),(-.006,top),(-backset+.006,top),(-backset,top-.006)]
        for i in range(7):
            t=(i-3)/3
            y=crown_y+(ends_y-crown_y)*t*t
            points.extend((half_span*t,y+dy,z) for dy,z in profile)
        faces=[tuple(range(7,-1,-1)),tuple(range(48,56))]
        faces.extend((i*8+j,i*8+(j+1)%8,(i+1)*8+(j+1)%8,(i+1)*8+j)
                     for i in range(6) for j in range(8))
        poly(name,points,faces,mat)

    bowed_beam("Curved collision beam",1.337,3.572,3.663,.176,.61,.835,"gear")
    for i in range(3):
        bowed_beam("Anticlimber rolled blade",.87,3.682,3.750,.103,.672+i*.056,.702+i*.056,"gear")
    for s in (-1,1):
        # Two ladder rungs descend behind the corner of the collision beam.
        x = s*1.115
        for dx in (-.129,.129):
            rod("Pilot ladder bracket",(x+dx,3.419,.643),(x+dx,3.505,.40),.014,"gear",8)
        for zz, yy in ((.407,3.50),(.507,3.466)):
            rod("Pilot ladder rung",(x-.13,yy,zz),(x+.13,yy,zz),.016,"gear",8)
        # Triangular brackets rake the rail pilot back towards the car frame.
        sides=[(s*.73,3.35,.635),(s*.73,3.505,.616),(s*.73,3.643,.157),(s*.73,3.43,.157)]
        verts=sides+[(x+s*.075,y,z) for x,y,z in sides]
        faces=[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
        poly("Pilot raking support",verts,[tuple(reversed(face)) for face in faces] if s<0 else faces,"gear")
        rod("Pilot diagonal stay",(s*.30,3.28,.57),(s*.73,3.51,.22),.032,"gear",8)
    bowed_beam("Low rail pilot blade",.857,3.569,3.686,.081,.106,.219,"gear")
    rod("Coupler buffer barrel",(0,3.153,.445),(0,3.554,.445),.117,"gear",16)
    ring("Buffer compression collar",(0,3.314,.445),(0,3.392,.445),.147,.104,"trim",16)
    box("Coupler yoke",(0,3.476,.445),(.384,.158,.213),"gear",.024)
    cab_stamping("Automatic coupler funnel plate",(0,3.704,.454),u,v,
                 (.385,.223,.029),(.149,.127,.018),(.070,0),.152,"gear",return_edge=True)
    box("Funnel blind socket",(-.072,3.546,.454),(.18,.017,.145),"recess",.014)
    rod("Automatic coupler alignment nose",(.094,3.691,.454),(.094,3.727,.454),.044,"trim",8)
    rod("Coupler centering pin",(.094,3.723,.454),(.094,3.742,.454),.030,"gear",8)
    box("Coupler pneumatic manifold",(0,3.588,.321),(.313,.177,.059),"gear",.013)
    for sx in (-1,1):
        rod("Manifold air port",(sx*.094,3.666,.321),(sx*.094,3.691,.321),.020,"trim",10)


# Rotational sections use axial metres and radii. Separate face bands let the
# tread polish and the cast wheel web share exactly the same machined profile.
def turned(name, center, axis, profile, bands, sides=24):
    cx, cy, cz = center

    def point(distance, radius, angle):
        a = radius * math.cos(angle)
        b = radius * math.sin(angle)
        if axis == "X":
            return (cx + distance, cy + a, cz + b)
        if axis == "-X":
            return (cx - distance, cy - a, cz + b)
        if axis == "Y":
            return (cx + b, cy + distance, cz + a)
        return (cx + a, cy + b, cz + distance)

    for k, mat in enumerate(bands):
        first = [point(*profile[k], j * math.tau / sides) for j in range(sides)]
        second = [point(*profile[k + 1], j * math.tau / sides) for j in range(sides)]
        faces = [(j, (j + 1) % sides, sides + (j + 1) % sides, sides + j)
                 for j in range(sides)]
        poly(name + " band " + str(k + 1), first + second, faces, mat, smooth=True)
        if k == 0:
            poly(name + " inside face", first, [tuple(reversed(range(sides)))], mat)
        if k == len(bands) - 1:
            poly(name + " outside face", second, [tuple(range(sides))], mat)


def side_casting(name, side, xmin, xmax, profile, mat="gear"):
    # profile is an outline in the longitudinal/elevation plane.
    area = sum(y * profile[(i + 1) % len(profile)][1] -
               z * profile[(i + 1) % len(profile)][0]
               for i, (y, z) in enumerate(profile))
    if area * side < 0:
        profile = list(reversed(profile))
    count = len(profile)
    verts = [(side * x, y, z) for x in (xmin, xmax) for y, z in profile]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces.extend((i, (i + 1) % count, count + (i + 1) % count, count + i)
                 for i in range(count))
    poly(name, verts, faces, mat)


def coil_spring(name, center, height, radius, wire):
    cx, cy, cz = center
    steps, facets, turns = 28, 4, 3.5
    verts = []
    for i in range(steps + 1):
        theta = math.tau * turns * i / steps
        for j in range(facets):
            phi = math.tau * j / facets
            r = radius + wire * math.cos(phi)
            verts.append((cx + r * math.cos(theta), cy + r * math.sin(theta),
                          cz + height * i / steps + wire * math.sin(phi)))
    faces = [(facets * i + j, facets * (i + 1) + j,
              facets * (i + 1) + (j + 1) % facets, facets * i + (j + 1) % facets)
             for i in range(steps) for j in range(facets)]
    faces.extend([tuple(range(facets)), tuple(reversed(range(steps * facets, (steps + 1) * facets)))])
    poly(name, verts, faces, "gear", smooth=True)


def detail_bogie(label, yc):
    group(label + " — running gear")
    wheel_z = 0.29
    wheel_profile = [(-.071, .091), (-.058, .196), (-.071, .268), (-.067, .290),
                     (-.052, .290), (-.041, .285), (0, .290), (.056, .284),
                     (.053, .242), (.022, .178), (.056, .092)]
    wheel_bands = ["gear"] * 3 + ["trim"] * 5 + ["gear"] * 2
    for yf in (yc - .57, yc + .57):
        rod("Through axle", (-1.055, yf, wheel_z), (1.055, yf, wheel_z), .073, "gear", 12)
        for side in (-1, 1):
            turned("Steel wheel", (side * .7525, yf, wheel_z),
                   "X" if side > 0 else "-X", wheel_profile, wheel_bands, sides=20)
            # A cast shoe follows the rear face of each tread; its hanger reaches the side frame.
            direction = 1 if yf < yc else -1
            shoe = [(yf + direction * r * math.cos(a), wheel_z + r * math.sin(a))
                    for r, arc in ((.306, (-.54, -.20, .15, .53)),
                                   (.355, (.53, .15, -.20, -.54))) for a in arc]
            side_casting("Brake shoe", side, .705, .805, shoe)
            rod("Shoe hanger", (side * .815, yf + direction * .32, .36),
                (side * .975, yf + direction * .29, .55), .027, "gear", 7)
            box("Journal axlebox", (side * 1.005, yf, .308), (.227, .245, .205), "gear", .014)
            rod("Journal cover", (side * 1.11, yf, .31), (side * 1.146, yf, .31),
                .102, "gear", 12)
            rod("Grease cap", (side * 1.14, yf, .31), (side * 1.173, yf, .31),
                .052, "gear", 8)
            for a in (0, math.tau / 3, 2 * math.tau / 3):
                dy, dz = .072 * math.cos(a), .072 * math.sin(a)
                rod("Axlebox cover nut", (side * 1.141, yf + dy, .31 + dz),
                    (side * 1.152, yf + dy, .31 + dz), .012, "trim", 6)

    # End horns bridge the axleboxes, then dip to form the visible spring cradle.
    frame_outline = [(-.90, .334), (-.83, .477), (-.72, .548), (-.40, .56),
                     (-.30, .52), (-.19, .385), (.19, .385), (.30, .52), (.40, .56),
                     (.72, .548), (.83, .477), (.90, .334), (.78, .324), (.704, .431),
                     (.476, .447), (.395, .419), (.254, .299), (-.254, .299),
                     (-.395, .419), (-.476, .447), (-.704, .431), (-.78, .324)]
    for side in (-1, 1):
        side_casting("Cast truck sideframe", side, .972, 1.095,
                     [(yc + y, z) for y, z in frame_outline])
        box("Spring bolster", (side * 1.00, yc, .615), (.235, .535, .057), "gear", .012)
        for sy in (-.138, .138):
            x, y = side * 1.02, yc + sy
            rod("Lower spring seat", (x, y, .355), (x, y, .397), .1, "gear", 10)
            coil_spring("Primary helical spring", (x, y, .400), .182, .070, .014)
            rod("Upper spring seat", (x, y, .577), (x, y, .606), .092, "gear", 10)
        rod("Hydraulic damper", (side * .92, yc + .35, .468), (side * .92, yc + .21, .596),
            .031, "gear", 8)
        rod("Damper piston", (side * .92, yc + .21, .596), (side * .92, yc + .14, .668),
            .017, "trim", 8)
        rod("Air spring bellows", (side * .90, yc, .610), (side * .90, yc, .713),
            .146, "rubber", 12)
    box("Bolster crossbeam", (0, yc, .617), (1.98, .256, .135), "gear", .018)
    for y in (yc - .80, yc + .80):
        rod("Brake rigging tie bar", (-1.014, y, .331), (1.014, y, .331), .031, "gear", 8)


def detail_running_gear():
    for label, yc in (("Front bogie", 2.06), ("Rear bogie", -2.28)):
        detail_bogie(label, yc)

    group("Underframe — electrical and pneumatic equipment")
    for x in (-.82, .82):
        box("Underframe longitudinal", (x, -.08, .66), (.123, 6.75, .118), "gear", .010)

    for side in (-1, 1):
        for y, length, kind in ((-.77, .68, "Battery"), (.12, .90, "Inverter")):
            x = side * .95
            box(kind + " cradle", (x, y, .388), (.51, length + .045, .045), "gear", .008)
            box(kind + " enclosure", (x, y, .538), (.472, length, .288), "gear", .015)
            for off in (-.29, .29):
                box("Cradle drop hanger", (side * .78, y + off * length, .617),
                    (.054, .064, .218), "gear")
            panel(kind + " service cover", (side * 1.197, y, .543), (0, side, 0), (0, 0, 1),
                  length - .044, .239, .021, .022, "gear")
            if kind == "Inverter":
                panel("Inverter vent recess", (side * 1.211, y, .546), (0, side, 0), (0, 0, 1),
                      length * .63, .145, .01, .010, "recess")
                for z in (.494, .519, .544, .569, .594):
                    box("Pressed vent lip", (side * 1.224, y, z), (.021, length * .60, .011),
                        "gear")
            for offset in (-.43, .43):
                box("Cabinet latch", (side * 1.218, y + offset * length, .566),
                    (.022, .032, .072), "trim")
        # Cylindrical compressed-air vessels sit inboard of the electrical cabinets.
        x = side * .36
        tank_profile = [(-.63, .035), (-.615, .086), (-.578, .131), (-.51, .153),
                        (.51, .153), (.578, .131), (.615, .086), (.63, .035)]
        turned("Drawn air reservoir", (x, -.16, .464), "Y", tank_profile,
               ["gear"] * (len(tank_profile) - 1), sides=16)
        for y in (-.50, .18):
            ring("Reservoir belly strap", (x, y - .022, .464), (x, y + .022, .464),
                 .159, .151, "gear", 12)
            for dx in (-.156, .156):
                box("Tank strap hanger", (x + dx, y, .558), (.022, .04, .204), "gear")
        for xpipe in (.575, .636):
            xpipe *= side
            path = [(xpipe, -1.46, .578), (xpipe, -.98, .578), (xpipe, -.82, .528),
                    (xpipe, .54, .528), (xpipe, .73, .578), (xpipe, 1.25, .578)]
            for a, b in zip(path, path[1:]):
                rod("Rigid train pipe", a, b, .020, "gear", 6)
        rod("Drain cock", (x, -.44, .274), (x, -.44, .322), .021, "trim", 6)


def pod_loft(name, yc, sections, mat):
    # Chamfered corners and a tapered upper perimeter form the folded sheet-metal cover.
    verts = []
    for half_x, half_y, chamfer, z in sections:
        loop = [(-half_x + chamfer, -half_y), (half_x - chamfer, -half_y),
                (half_x, -half_y + chamfer), (half_x, half_y - chamfer),
                (half_x - chamfer, half_y), (-half_x + chamfer, half_y),
                (-half_x, half_y - chamfer), (-half_x, -half_y + chamfer)]
        verts.extend((x, yc + y, z) for x, y in loop)
    faces = [tuple(reversed(range(8)))]
    for k in range(len(sections) - 1):
        faces.extend((k * 8 + j, k * 8 + (j + 1) % 8, (k + 1) * 8 + (j + 1) % 8,
                      (k + 1) * 8 + j) for j in range(8))
    faces.append(tuple(range(len(verts) - 8, len(verts))))
    poly(name, verts, faces, mat)


def exhaust_fan(y):
    z0 = 3.263
    rod("Condenser fan well", (0, y, 3.257), (0, y, z0), .236, "recess", 24)
    for j in range(7):
        angle = math.tau * j / 7
        # Swept paddles pitch upward at their trailing edge and disappear under the guard.
        outline = [(.046, .00, .003), (.14, .09, .008), (.223, .27, .009),
                   (.219, .54, .004), (.145, .44, .001), (.06, .31, .000)]
        verts = [(r * math.cos(angle + a), y + r * math.sin(angle + a), z0 + z)
                 for r, a, z in outline]
        poly("Condenser fan blade", verts, [tuple(range(len(verts)))], "gear")
    rod("Fan motor hub", (0, y, z0), (0, y, 3.277), .052, "gear", 12)
    ring("Raised guard shroud", (0, y, 3.255), (0, y, 3.30), .245, .233, "roof", 28)
    for radius in (.079, .145, .205):
        verts = [(r * math.cos(math.tau * j / 24), y + r * math.sin(math.tau * j / 24), z)
                 for r, z in ((radius - .0035, 3.285), (radius + .0035, 3.290)) for j in range(24)]
        faces = [(j, j + 24, 24 + (j + 1) % 24, (j + 1) % 24) for j in range(24)]
        poly("Wire guard hoop", verts, faces, "gear")
    for j in range(3):
        a = math.pi * j / 3
        dx, dy = .235 * math.cos(a), .235 * math.sin(a)
        rod("Radial grille stay", (-dx, y - dy, 3.293), (dx, y + dy, 3.293),
            .004, "trim", 6)


def detail_roof():
    group("Roof — condenser, intakes and service panels")
    yc = .65
    pod_loft("Vibration isolator skirt", yc, [(.484, 1.11, .060, 2.945),
             (.491, 1.12, .062, 3.008)], "rubber")
    pod_loft("Drain pan and toe", yc, [(.525, 1.160, .070, 3.001), (.530, 1.16, .070, 3.036),
             (.512, 1.145, .070, 3.052)], "gear")
    pod_loft("Sloped condenser housing", yc, [(.516, 1.143, .072, 3.044),
             (.516, 1.140, .072, 3.077), (.432, .996, .059, 3.251),
             (.423, .987, .056, 3.257)], "roof")
    # Ductwork lies flush to the inclined wall. Inset black plenums sit behind individual louvers.
    slope = (.516 - .432) / (3.251 - 3.077)
    tilt = math.atan(slope)
    for side in (-1, 1):
        up = (-side * math.sin(tilt), 0, math.cos(tilt))
        tangent = (0, side, 0)
        intake_z = 3.158
        surface_x = .516 - slope * (intake_z - 3.077)
        for offset, width in ((.57, .59), (-.14, .66)):
            y = yc + offset
            panel("Dark fin-bank intake", (side * (surface_x + .003), y, intake_z),
                  tangent, up, width, .122, .014, .009, "recess")
            frame("Intake folded bezel", (side * (surface_x + .008), y, intake_z + .002),
                  tangent, up, width + .025, .143, .014, .012, .011, "roof", steps=1)
            for k in range(13):
                louver_y = y + (k - 6) * width / 14
                # Two bends catch a narrow highlight across each dark intake slot.
                verts = [(side * (surface_x + dx) + up[0] * h, louver_y + side * dy,
                          intake_z + up[2] * h) for h in (-.05, .05)
                         for dx, dy in ((.007, -.006), (.016, -.002), (.011, .006))]
                poly("Vertical intake fin", verts, [(0, 1, 4, 3), (1, 2, 5, 4)], "gear")
        for y in (yc - .76, yc + .05, yc + .85):
            box("HVAC mounting foot", (side * .514, y, 2.963), (.13, .086, .058), "gear")
            rod("Isolation stud", (side * .555, y, 2.988), (side * .555, y, 3.005),
                .019, "trim", 6)

    for y in (yc + .18, yc + .708):
        exhaust_fan(y)
    for y, length in ((yc - .75, .367), (yc - .329, .422)):
        panel("Hatch gasket", (0, y, 3.259), (1, 0, 0), (0, 1, 0),
              .768, length, .029, .008, "gear")
        panel("Removable service lid", (0, y, 3.267), (1, 0, 0), (0, 1, 0),
              .749, length - .014, .025, .011, "roof")
        for x in (-.337, .337):
            for dy in (-length * .34, length * .34):
                rod("Captive lid screw", (x, y + dy, 3.270), (x, y + dy, 3.276),
                    .012, "trim", 6)
    for side in (-1, 1):
        # The conduit and outboard hatch follow the crown curvature at this lateral station.
        x = side * .70
        waypoints = [(x, -3.17, 2.942), (x, -3.06, 2.970), (x, 2.36, 2.970),
                     (x, 2.47, 2.942)]
        for a, b in zip(waypoints, waypoints[1:]):
            rod("Jacketed roof conduit", a, b, .015, "gear", 8)
        for y in (-2.84, -2.03, -1.22, -.41, .40, 1.21, 2.02):
            box("Conduit saddle", (x, y, 2.955), (.068, .045, .034), "roof")
        u = (0, side, 0)
        v = (-side * .979, 0, .204)
        hatch = (side * 1.038, 1.40, 2.891)
        panel("Eave access cover", hatch, u, v, .518, .26, .018, .019, "roof")
        frame("Eave hatch standing seam", (hatch[0] + side * .003, hatch[1], hatch[2] + .010),
              u, v, .518, .26, .018, .013, .013, "trim", steps=2)

    group("Roof — cab air horn and aerial")
    pod_loft("Horn mounting shoe", 2.53, [(.112, .231, .030, 2.966), (.096, .219, .024, 3.024)], "roof")
    bell_y = 2.63
    turned("Air horn bell", (0, bell_y, 3.098), "Y",
           [(-.21, .028), (-.14, .040), (-.046, .035), (.049, .057), (.095, .070)],
           ["gear", "roof", "roof", "roof"], 14)
    rod("Horn mouth shadow", (0, bell_y + .095, 3.098), (0, bell_y + .096, 3.098),
        .062, "recess", 14)
    box("Horn pedestal", (0, 2.49, 3.049), (.068, .095, .07), "gear", .009)
    rod("Aerial foot", (.24, 2.27, 2.971), (.24, 2.27, 3.025), .041, "rubber", 10)
    rod("Stub antenna", (.24, 2.27, 3.025), (.24, 2.245, 3.159), .012, "gear", 8)


def verify_and_export(objects):
    """Use the actual tessellated scene, with the same axis conversion as glTF."""
    coordinates = []
    triangles = 0
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        coordinates.extend(tuple(obj.matrix_world @ v.co) for v in mesh.vertices)
    xyz = np.asarray(coordinates)
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    game = xyz[:, [0, 2, 1]].copy()
    game[:, 2] *= -1
    game_low, game_high = game.min(axis=0), game.max(axis=0)
    print(f"{ASSET} | Blender XYZ {low} .. {high} | size {high-low} m")
    print(f"{ASSET} | Godot XYZ {game_low} .. {game_high} | size {game_high-game_low} m")
    print(f"{ASSET} | {triangles:,} triangles | nose Blender +Y / Godot -Z")
    if abs(low[2]) > .005 or not np.allclose(high-low, (2.90,7.50,3.30), atol=.03, rtol=0):
        raise ValueError("C06 dimensions or rail datum outside blueprint tolerance")
    if not np.allclose((low[1], high[1]), (-3.75, 3.75), atol=.005, rtol=0):
        raise ValueError("C06 mating plane or nose tip shifted off station")
    if not 12000 <= triangles <= 45000:
        raise ValueError(f"C06 triangle budget exceeded or detail missing: {triangles}")
    GLB.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(GLB), export_format='GLB', export_apply=True,
                                       export_yup=True, export_materials='EXPORT', export_image_format='AUTO')
    if result != {'FINISHED'}:
        raise RuntimeError(f"glTF export returned {result}")
    print(f"Wrote {GLB}")


def main():
    global chamfer
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assemblies.clear()
    chamfer = chamfer_template()
    library = create_materials()
    detail_carbody()
    detail_bulkhead()
    detail_sides()
    detail_cab()
    detail_running_gear()
    detail_roof()
    objects = [batch.mesh_object(library) for batch in assemblies.values()]
    bpy.context.view_layer.update()
    verify_and_export(objects)


if __name__ == "__main__":
    main()

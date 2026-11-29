"""Build the four-metre C01 platform screen door in Blender 5.2.1.

Run gen_textures_C01_screen_door.py with system Python first. Coordinates in the
fabrication drawing are metres; -Y is the passenger side. Each assembly exports
as one static mesh, with UVs authored after machining the bevels.
"""
import math
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "textures" / "C01_screen_door"
TARGET = HERE.parents[1] / "godot/assets/b2_props/blender/C01_screen_door.glb"
FINISH = {"steel": "gunmetal", "fascia": "fascia", "alloy": "brushed",
          "tile": "tile", "concrete": "concrete", "rubber": "rubber",
          "glass": "glass", "plaque": "plaque", "hazard": "hazard"}
parts = []


class Part:
    def __init__(self, name, vertices, faces, material, bevel=0, segments=1,
                 uv=None, smooth=()):
        self.name = name
        self.vertices = vertices
        self.faces = faces
        self.material = material
        self.bevel = bevel
        self.segments = segments
        self.uv = uv
        self.smooth = smooth
        self.low = tuple(min(p[i] for p in vertices) for i in range(3))
        self.high = tuple(max(p[i] for p in vertices) for i in range(3))


def extrusion_faces(count):
    faces = [tuple(range(count)), tuple(reversed(range(count, count * 2)))]
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, i + count, j + count, j))
    return faces


def prism(name, profile, y_front, y_back, material, bevel=0.001, uv=None, segments=2):
    area2 = sum(x * profile[(i + 1) % len(profile)][1]
                - z * profile[(i + 1) % len(profile)][0]
                for i, (x, z) in enumerate(profile))
    if area2 < 0:
        profile = list(reversed(profile))
    vertices = [(x, y, z) for y in (y_front, y_back) for x, z in profile]
    parts.append(Part(name, vertices, extrusion_faces(len(profile)), material, bevel, segments, uv))


def box(name, center, size, material, bevel=0.003, segments=2, uv=None):
    x, y, z = center
    w, d, h = (v / 2 for v in size)
    prism(name, [(x-w, z-h), (x+w, z-h), (x+w, z+h), (x-w, z+h)],
          y-d, y+d, material, bevel, uv, segments)


def section_x(name, x0, x1, profile_yz, material, bevel=0.002, segments=2):
    """Extrude a formed sill or folded cover along the station frontage."""
    # The -X cap is clockwise in the (Y,Z) plane.
    yz = list(profile_yz)
    if sum(y * yz[(i+1) % len(yz)][1] - z * yz[(i+1) % len(yz)][0]
           for i, (y, z) in enumerate(yz)) > 0:
        yz.reverse()
    vertices = [(x, y, z) for x in (x0, x1) for y, z in yz]
    parts.append(Part(name, vertices, extrusion_faces(len(yz)), material, bevel, segments))


def shaft_faces(rings, sides):
    faces = [tuple(reversed(range(sides)))]
    for a in range(rings - 1):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((a*sides+i, a*sides+j, (a+1)*sides+j, (a+1)*sides+i))
    faces.append(tuple(range((rings-1)*sides, rings*sides)))
    return faces


def rod(name, start, end, radius, material, sides=16, bevel=0.001):
    origin = np.array(start)
    delta = np.subtract(end, start)
    length = np.linalg.norm(delta)
    axis = delta / length
    basis = np.cross(axis, (1, 0, 0) if abs(axis[0]) < 0.8 else (0, 1, 0))
    basis /= np.linalg.norm(basis)
    other = np.cross(axis, basis)
    directions = [math.cos(i*math.tau/sides)*basis + math.sin(i*math.tau/sides)*other
                  for i in range(sides)]
    chamfer = min(bevel, radius * 0.24, length * 0.23)
    rings = ([(0, radius-chamfer), (chamfer, radius),
              (length-chamfer, radius), (length, radius-chamfer)]
             if chamfer else [(0, radius), (length, radius)])
    vertices = [tuple(origin + dist*axis + rad*t) for dist, rad in rings for t in directions]
    faces = shaft_faces(len(rings), sides)
    smooth = range(1, len(faces)-1) if sides >= 12 else ()
    parts.append(Part(name, vertices, faces, material, smooth=smooth))


def bolt(name, x, y, z, r=0.012, side=-1, axis="Y"):
    """One lathed captive washer with a hex crown and a real recessed Allen socket."""
    # Sampling each hex flat at its midpoint also fits the circular washer to
    # the hex without mid-face fans or a coincident black decal.
    sides = 12
    levels = [(0.0, 1.00, False), (0.17, 1.00, False), (0.24, .92, False),
              (0.24, .77, True), (.57, .77, True), (.67, .66, True),
              (.67, .32, True), (.38, .32, True)]
    vertices = []
    for height, rad, hexagon in levels:
        for i in range(sides):
            a = i * math.tau / sides
            scale = r * rad * (math.cos(math.pi/6) if hexagon and i % 2 else 1)
            dx, dy, dz = math.cos(a)*scale, side*height*r, -side*math.sin(a)*scale
            # Rotate the local Y fastener axis onto an end cover or flange.
            if axis == "X":
                dx, dy = dy, -dx
            elif axis == "Z":
                dy, dz = -dz, dy
            vertices.append((x+dx, y+dy, z+dz))
    parts.append(Part(name, vertices, shaft_faces(len(levels), sides), "alloy"))


def build_sill():
    box("Cast concrete toe", (0, 0, 0.054), (3.994, 0.332, 0.108), "concrete", .004)
    # Individually bedded ceramic tiles. Mortar is visible through the joints
    # and where the end of the second passenger-side tile has spalled.
    for side in (-1, 1):
        y = .169 * side
        for i in range(10):
            left, right = -1.998+i*.4+.002, -1.998+(i+1)*.4-.002
            profile = [(left, .006), (right, .006), (right, .104), (left, .104)]
            if side == -1 and i == 1:
                profile = [(left,.006), (right,.006), (right,.076),
                           (right-.011,.080), (right-.022,.101), (right-.037,.104), (left,.104)]
            prism("Glazed teal curb tile", profile, y-.004, y+.004, "tile", .0012, segments=1)
    for x in (-1.995, 1.995):
        box("Curb end tile", (x,0,.055), (.010,.332,.098), "tile", .0014, 1)

    # One bent cross-section actually descends into both guideways. The top
    # surface is absent over the grooves, even when viewed from above.
    sill_profile = [(-.175,.109),(.175,.109),(.175,.146),(.165,.157),
                    (.085,.157),(.083,.135),(.057,.135),(.055,.157),
                    (-.013,.157),(-.015,.132),(-.045,.132),(-.047,.157),
                    (-.163,.157),(-.175,.145)]
    section_x("Rolled stainless twin-channel threshold", -2, 2, sill_profile, "alloy", .0013)
    for y in (-.030,.070):
        box("Guideway liner", (0,y,.136 if y>0 else .133), (3.990,.020,.002),
            "rubber", .0005, 1)
    for i in range(6):
        y = -.151 + i*.015
        rib = [(y-.003,.156), (y+.003,.156), (y+.002,.160), (y-.001,.160)]
        section_x("Anti-slip drawn rib", -1.982, 1.982, rib, "alloy", .0005, 1)
    for x in (-1.78,-.65,.23,1.07,1.74):
        for y in (-.030,.070):
            box("Isolated guide shoe", (x,y,.150), (.066,.016,.032), "steel", .002)


def build_posts():
    # Open channels recessed between a rear spine and two steel cheeks.
    for x, width in ((-1.908,.171),(.334,.132),(1.909,.174)):
        box("Mullion structural spine", (x,.035,1.041), (width-.019,.167,1.764), "steel", .008)
        for sign in (-1,1):
            box("Deep rolled mullion cheek", (x+sign*(width/2-.018),-.046,1.044),
                (.036,.151,1.764), "steel", .004)
        box("Recessed post face", (x,-.102,1.049), (width-.066,.014,1.750), "steel", .003)
        box("Rear service cover", (x,.127,1.045), (width-.021,.022,1.742), "steel", .004)
        box("Post foot flange", (x,-.003,.178), (width+.008,.300,.036), "alloy", .005)
        box("Socket boot", (x,-.002,.249), (width+.002,.258,.125), "steel", .006)
        for dx in (-width*.29, width*.29):
            for y in (-.142,.138):
                bolt("Floor flange anchor", x+dx, y, .196, .0075, side=1, axis="Z")
        for side in (-1,1):
            for z in (.263,.976,1.832):
                front, back = (-.131,.127) if z == .263 else (-.109,.138)
                bolt("Post inspection screw", x, front if side < 0 else back, z, .010, side)
    # Recoverable face strips engage the vertical keys on the platform side.
    for x in (-1.836,.269,.398,1.827):
        box("Bumper seal retaining strip", (x,-.063,1.049), (.014,.089,1.744), "alloy", .002)
        box("EPDM blade seal", (x,-.080,1.048), (.017,.072,1.730), "rubber", .004)


def build_header():
    shell = [(-.111,1.923),(.117,1.923),(.146,1.970),(.146,2.349),
             (.110,2.392),(-.117,2.392),(-.147,2.354),(-.147,1.989)]
    section_x("Header folded pressure housing", -1.992,1.992,shell,"steel",.005)
    cap = [(-.112,1.920),(.118,1.920),(.164,1.979),(.164,2.343),
           (.117,2.400),(-.119,2.400),(-.163,2.350),(-.163,1.995)]
    for x0,x1 in ((-1.990,-1.867),(1.867,1.990)):
        section_x("Full-depth chamfered end casting", x0,x1,cap,"steel",.004)
        for side in (-1,1):
            for z in (2.044,2.321):
                bolt("Header end cap fixing",(x0+x1)/2,-.163 if side < 0 else .164,z,.014,side)
        sign = -1 if x0 < 0 else 1
        cover = [(-.113,2.003),(.114,2.003),(.134,2.023),(.134,2.328),
                 (.104,2.358),(-.101,2.358),(-.135,2.324),(-.135,2.025)]
        section_x("Removable track-end inspection plate", *sorted((1.989*sign,1.995*sign)),
                  cover, "steel", .0025)
        for y in (-.108,.108):
            for z in (2.032,2.326):
                bolt("End lid captive screw", 1.995*sign, y, z, .007, side=sign, axis="X")
    for x0,x1 in ((-1.858,-1.067),(-1.061,.785),(.791,1.858)):
        w, xm = x1-x0,(x1+x0)/2
        box("Lift-off crown skin",(xm,0,2.394),(w,.226,.009),"alloy",.002)
        for side in (-1,1):
            depth = -.152 if side==-1 else .151
            box("Gasketed fascia access plate", (xm,depth,2.186), (w,.012,.319),
                "fascia",.003,2,"panel")
            for u in (.045,.955):
                for v in (.12,.88):
                    bolt("Fascia captive fixing", x0+w*u,depth+side*.006,
                         2.186+(v-.5)*.319,.009,side)
    for side in (-1,1):
        box("Lower fascia rolled lip",(0,side*.145,2.008),(3.731,.017,.025),"alloy",.0025)

    # Passenger-side station plate, offset from the access-panel seams.
    px, pz = -.106, 2.191
    box("Plaque isolation gasket",(px,-.159,pz),(.714,.010,.233),"rubber",.004)
    box("Etched four-bolt B2-0 data plate",(px,-.165,pz),(.700,.006,.224),
        "plaque",.003,2,"plaque")
    for a in (-1,1):
        for b in (-1,1):
            bolt("Station plate set screw",px+a*.315,-.168,pz+b*.224*.39,.007)
    # Dark recess behind a four-sided rebated frame; the signal is set back
    # from the steel rim and only three of the amber emitters are live.
    xm, zm = -.776, 1.958
    section_x("Indicator pocket back and sloped mounting web", xm-1.035, xm+1.035,
              [(-.143,1.925),(-.111,1.925),(-.108,1.991),(-.143,1.991)], "steel", .002)
    box("Indicator rear light trap",(xm,-.141,zm),(2.052,.014,.062),"rubber",.003)
    for s in (-1,1):
        box("Signal bezel lip",(xm,-.149,zm+s*.028),(2.061,.018,.010),"alloy",.002)
        box("Signal bezel cheek",(xm+s*1.026,-.149,zm),(.012,.018,.058),"steel",.002)
    for i in range(22):
        x = xm + (i-10.5)*.082
        box("Prismatic signal lens",(x,-.150,zm),(.064,.005,.014),
            "led" if i in (18,19,20) else "smoke",.0015,1)


def build_left_leaf():
    # The glass projects into the gasket lips on every edge; the metal stops
    # are fastened to the travelling leaf and sit forward of the laminate.
    for x in (-1.792,.209):
        box("Gliding leaf stile",(x,-.054,1.025),(.079,.104,1.704),"steel",.005)
    for z,h in ((.234,.129),(1.851,.118)):
        box("Leaf cross rail",(-.792,-.056,z),(1.965,.105,h),"steel",.005)
        box("Wear strip on cross rail",(-.792,-.109,z),(1.945,.012,h*.40),"alloy",.002)
    for x in (-1.752,.169):
        box("Rebate upright",(x,-.052,1.039),(.032,.068,1.543),"rubber",.003)
        box("Snap-in glazing bead",(x,-.089,1.039),(.024,.010,1.548),"alloy",.002)
    for z in (.299,1.793):
        box("Rebate sill",(-.791,-.052,z),(1.937,.068,.026),"rubber",.002)
        box("Horizontal glazing bead",(-.791,-.089,z),(1.944,.010,.018),"alloy",.001)
    for x in (-1.791,.211):
        for z in (.222,.584,1.431,1.847):
            bolt("Moving sash cover screw",x,-.107,z,.008)
    # A bridge handle with a real finger gap, return posts and a latch tongue.
    x = .202
    box("Handle escutcheon",(x,-.111,1.029),(.066,.013,.347),"alloy",.006)
    for z in (.885,1.173):
        bolt("Escutcheon fixing",x,-.118,z,.006)
    for z in (.923,1.135):
        rod("Handle return boss",(x,-.116,z),(x,-.149,z),.015,"alloy",20,.002)
    rod("Brushed vertical pull",(x,-.150,.914),(x,-.150,1.144),.012,"alloy",24,.003)
    rod("Textured handle grip",(x,-.150,.946),(x,-.150,1.111),.013,"rubber",24,.0018)
    box("Latch keep",(.276,-.038,1.012),(.038,.090,.103),"steel",.003)
    box("Exposed latch tongue",(.253,-.056,1.015),(.035,.023,.033),"alloy",.002)


def build_outer_glass():
    box("Laminated impact-side lite",(-.791,-.071,1.046),(1.936,.006,1.505),
        "glass",0,uv="panel")


def build_inner_glass():
    box("Air-spaced inner safety lite",(-.791,-.037,1.046),(1.936,.006,1.505),
        "laminate",0)


def build_mechanism():
    # Fixed C-rail, with an open mouth so the rollers can be seen from the platform.
    box("Slideway rear web", (1.110, 0.088, 1.826), (1.420, 0.035, 0.185), "steel", 0.004)
    box("Slideway crown", (1.110, 0.018, 1.900), (1.420, 0.201, 0.040), "steel", 0.005)
    box("Race mounting ledge", (1.110, 0.041, 1.707), (1.420, 0.132, 0.014), "steel", 0.002)
    box("Slideway lower race", (1.110, 0.004, 1.723), (1.420, 0.050, 0.019), "alloy", 0.003)
    box("Hazard fascia backing", (1.110, -0.085, 1.873), (1.412, 0.044, 0.085), "steel", 0.006)
    box("Rail hazard insert", (1.110, -0.108, 1.874), (1.384, 0.004, 0.057), "hazard", 0.001)

    # Trackside cleats tie into the header at the rear. The sloped gusset toes
    # leave the wheel line clear underneath.
    for x in (0.465, 1.115, 1.745):
        prism("Rear suspension gusset", [(x - 0.055, 1.918), (x - 0.055, 1.762),
              (x - 0.028, 1.762), (x + 0.055, 1.886), (x + 0.055, 1.918)],
              0.104, 0.125, "steel", 0.003)
        bolt("Suspension anchor", x - 0.027, 0.125, 1.868, r=0.010, side=1)

    # Two bobbin-shaped trucks roll in the lower race. The axle nut and wheel
    # lip remain visible below the removable warning fascia.
    for x in (1.182, 1.563):
        axle_z = 1.774
        rod("Trolley roller", (x, -0.028, axle_z), (x, 0.036, axle_z),
            0.041, "alloy", sides=24)
        rod("Roller retaining flange", (x, -0.039, axle_z), (x, -0.027, axle_z),
            0.050, "steel", sides=24)
        rod("Roller back flange", (x, 0.035, axle_z), (x, 0.046, axle_z),
            0.050, "steel", sides=24)
        prism("Trolley drop link", [(x - 0.033, 1.792), (x - 0.042, 1.765),
              (x - 0.019, 1.646), (x + 0.021, 1.646), (x + 0.035, 1.771),
              (x + 0.025, 1.792)], -0.055, -0.040, "steel", 0.003)
        rod("Roller axle hex", (x, -0.066, axle_z), (x, -0.055, axle_z),
            0.014, "alloy", sides=6)
        bolt("Hanger knuckle", x, -0.056, 1.666, r=0.010)

    # The moving remnant is parked against the right jamb. The kick rail and
    # the header cover still bridge the two sides of its shattered opening.
    x_mid = 1.393
    box("Moving sash upper bar", (x_mid, -0.013, 1.646), (0.622, 0.091, 0.052), "steel", 0.005)
    box("Moving sash cover", (x_mid, -0.013, 1.521), (0.581, 0.052, 0.208), "steel", 0.006)
    box("Cover bottom return", (x_mid, -0.017, 1.411), (0.586, 0.080, 0.017), "alloy", 0.002)
    box("Heel rail", (x_mid, -0.010, 0.237), (0.616, 0.095, 0.079), "steel", 0.006)
    box("Glazing bed", (x_mid, -0.008, 0.278), (0.553, 0.028, 0.012), "rubber", 0.001)
    for x in (1.161, 1.628):
        box("Sash anti-sway guide finger", (x,-.030,.170),
            (.051,.011,.064), "alloy", .002)

    for x, inward in ((1.106, 1), (1.680, -1)):
        box("Glazing stile", (x, -0.012, 0.940), (0.048, 0.079, 1.468), "steel", 0.004)
        box("Clip-on glazing bead", (x + inward * 0.020, -0.055, 0.834),
            (0.011, 0.010, 1.099), "alloy", 0.002)
        box("Stile compression seal", (x + inward * 0.026, -0.006, 0.841),
            (0.010, 0.028, 1.110), "rubber", 0.002)
        for z in (0.239, 1.434, 1.647):
            bolt("Sash counterscrew", x, -0.059, z, r=0.0065)
    box("Leading edge impact seal", (1.076, -0.011, 0.940),
        (0.016, 0.046, 1.450), "rubber", 0.005)

    # Unequal fracture teeth grow out of the gasket. Each outline is a single
    # piece of laminated glass, with thickness along the exposed broken edge.
    for name, outline in (
        ("Leading corner glass",
         [(1.131, 0.280), (1.331, 0.280), (1.315, 0.304), (1.292, 0.312),
          (1.267, 0.354), (1.260, 0.341), (1.236, 0.368), (1.209, 0.421),
          (1.195, 0.396), (1.173, 0.421), (1.170, 0.479), (1.151, 0.458),
          (1.131, 0.531)]),
        ("Heel glass flake",
         [(1.354, 0.280), (1.432, 0.280), (1.424, 0.299), (1.408, 0.307),
          (1.386, 0.294), (1.378, 0.303)]),
        ("Trailing corner glass",
         [(1.463, 0.280), (1.654, 0.280), (1.654, 0.654), (1.635, 0.626),
          (1.623, 0.543), (1.607, 0.556), (1.593, 0.466), (1.569, 0.447),
          (1.565, 0.468), (1.541, 0.393), (1.526, 0.410), (1.516, 0.358),
          (1.492, 0.347), (1.483, 0.310)]),
    ):
        prism(name, outline, -0.013, -0.005, "shard", 0.0005)

    # Stop damper in the pocket beyond the moving stile. A polished piston is
    # exposed above the wiper collar. Both eyes pin into the jamb backplate.
    cyl_x, cyl_y = 1.755, -0.018
    box("Damper backing channel", (cyl_x, 0.063, 0.920),
        (0.093, 0.038, 1.449), "steel", 0.005)
    for z in (0.367, 1.590):
        box("Damper clevis block", (cyl_x, 0.019, z), (0.073, 0.062, 0.087), "steel", 0.008)
        rod("Damper mounting eye", (cyl_x, -0.046, z), (cyl_x, 0.003, z),
            0.035, "steel", sides=20)
        bolt("Captive clevis pin", cyl_x, -0.046, z, r=0.011)
    for label, z0, z1, radius, surf in (
        ("Barrel base spigot", 0.386, 0.452, 0.017, "alloy"),
        ("Hydraulic cylinder", 0.443, 1.005, 0.034, "steel"),
        ("End cap", 0.435, 0.466, 0.039, "alloy"),
        ("Seal collar", 0.986, 1.019, 0.039, "alloy"),
        ("Wiper ring", 1.019, 1.027, 0.027, "rubber"),
        ("Exposed piston", 1.023, 1.565, 0.013, "alloy"),
        ("Piston eye locknut", 1.537, 1.566, 0.020, "steel"),
    ):
        rod(label, (cyl_x, cyl_y, z0), (cyl_x, cyl_y, z1), radius,
            surf, sides=6 if label.endswith("locknut") else 20)

    # External magnetic reed switch clipped to the barrel; the return cable
    # turns into the protected jamb chase and rises behind the upper clevis.
    rod("Switch clamp", (cyl_x, cyl_y, 0.816), (cyl_x, cyl_y, 0.838),
        0.037, "alloy", sides=20)
    box("Position sensor", (1.778, -0.045, 0.827), (0.024, 0.027, 0.081), "rubber", 0.004)
    cable = [(1.779, -0.040, 0.860), (1.782, -0.040, 0.879), (1.790, -0.039, 0.886),
             (1.804, -0.034, 0.894), (1.809, -0.029, 0.909), (1.809, -0.029, 1.636),
             (1.805, -0.022, 1.658), (1.792, -0.004, 1.674), (1.792, 0.010, 1.719)]
    for start, end in zip(cable, cable[1:]):
        rod("Reed switch lead", start, end, 0.004, "rubber", sides=8, bevel=0.0)
    for z in (1.030, 1.485):
        box("Cable saddle", (1.808, 0.002, z), (0.018, 0.080, 0.014), "alloy", 0.002)


def make_parts():
    assemblies = {}
    for name, operation in (("01 Tiled curb and twin guideways", build_sill),
                            ("02 Fixed stanchions", build_posts),
                            ("03 Riveted canopy and signal", build_header),
                            ("04 Left gliding sash and lock", build_left_leaf),
                            ("05 Inner safety lite", build_inner_glass),
                            ("06 Fractured platform lite", build_outer_glass),
                            ("07 Jammed carriage and damper", build_mechanism)):
        parts.clear()
        operation()
        assemblies[name] = parts.copy()
    # Isolate the transparent fragments from opaque machinery for engine sorting.
    mechanism = assemblies["07 Jammed carriage and damper"]
    assemblies["08 Glazing remnants"] = [p for p in mechanism if p.material == "shard"]
    assemblies["07 Jammed carriage and damper"] = [p for p in mechanism if p.material != "shard"]
    return assemblies


def face_material(part, normal):
    # Only the outer face carries the tape, fractures or engraved plate artwork.
    if part.material == "glass" and normal[1] > -.999:
        return "laminate" if abs(normal[1]) > .999 else "glass_edge"
    if part.material == "plaque" and normal[1] > -.999:
        return "alloy"
    if part.material == "shard" and abs(normal[1]) < .6:
        return "glass_edge"
    return part.material


def face_uv(part, position, normal):
    x,y,z = position
    nx,ny,nz = normal
    ay = abs(ny)
    if ay >= abs(nx) and ay >= abs(nz):
        if part.uv in ("panel","plaque") and ay > .999:
            u = (x-part.low[0]) / (part.high[0]-part.low[0])
            v = (z-part.low[2]) / (part.high[2]-part.low[2])
            if part.uv == "plaque":
                v = .18 + .64*v
            if part.material == "fascia" and part.low[0] < 0 < part.high[0]:
                u = 1-u
            return (u if ny < 0 else 1-u, v)
        h,v = (x if ny < 0 else -x),z
    elif abs(nx) >= abs(nz):
        h,v = (y if nx > 0 else -y),z
    else:
        h,v = x,(y if nz > 0 else -y)
    if part.material == "tile":
        # A complete glaze course between the visible mortar bed and the sill.
        return ((h+2)/1.20, (v-.004)/.104/8)
    period = {"rubber": .45, "hazard": .32}.get(part.material, 1.0)
    return (h / period,v / period)


def material_library(bpy):
    """Build exporter-readable Principled graphs with embedded PNGs."""
    library = {}
    finishes = {
        "laminate": ((.32,.47,.44), .110, .055),
        "glass_edge": ((.10,.33,.26), .165, .46),
        "shard": ((.36,.55,.51), .145, .30),
        "smoke": ((.028,.025,.019), .22, 1.0),
        "led": ((.84,.32,.038), .24, 1.0),
    }
    for key in (*FINISH, *finishes):
        mat = bpy.data.materials.new("C01 | " + key)
        library[key] = mat
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        nodes.clear()
        output = nodes.new("ShaderNodeOutputMaterial")
        output.location = (260, 60)
        shader = nodes.new("ShaderNodeBsdfPrincipled")
        shader.location = (-100, 60)
        links.new(shader.outputs["BSDF"], output.inputs["Surface"])
        if key in FINISH:
            uv = nodes.new("ShaderNodeTexCoord")
            uv.location = (-1100, 80)
            channels = ["albedo", "roughness", "metallic", "normal"]
            if key == "glass":
                channels.append("alpha")
            sockets = {"albedo": "Base Color", "roughness": "Roughness",
                       "metallic": "Metallic", "alpha": "Alpha"}
            for i, channel in enumerate(channels):
                filename = TEXTURES / f"{FINISH[key]}_{channel}.png"
                img = bpy.data.images.load(str(filename), check_existing=True)
                img.colorspace_settings.name = "sRGB" if channel == "albedo" else "Non-Color"
                img.pack()
                texture = nodes.new("ShaderNodeTexImage")
                texture.image = img
                texture.label = channel
                texture.location = (-830, 440-i*290)
                links.new(uv.outputs["UV"], texture.inputs["Vector"])
                if channel == "normal":
                    normal = nodes.new("ShaderNodeNormalMap")
                    normal.space = "TANGENT"
                    normal.uv_map = "UVMap"
                    normal.location = (-430, -340)
                    links.new(texture.outputs["Color"], normal.inputs["Color"])
                    links.new(normal.outputs["Normal"], shader.inputs["Normal"])
                else:
                    links.new(texture.outputs["Color"], shader.inputs[sockets[channel]])
        else:
            rgb, roughness, alpha = finishes[key]
            shader.inputs["Base Color"].default_value = (*rgb, 1)
            shader.inputs["Roughness"].default_value = roughness
            shader.inputs["Alpha"].default_value = alpha
        if key in ("glass","laminate","glass_edge","shard"):
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED"
            # The crack/tape layer appears once, from either side of the leaf.
            mat.use_backface_culling = key != "glass"
            shader.inputs["IOR"].default_value = 1.52
            shader.inputs["Specular IOR Level"].default_value = .53
        else:
            mat.use_backface_culling = True
        if key == "led":
            shader.inputs["Emission Color"].default_value = (1.0,.23,.017,1)
            shader.inputs["Emission Strength"].default_value = 2.4
    return library


def bevelled_geometry(part, bmesh):
    if not part.bevel:
        return part.vertices, part.faces, [i in part.smooth for i in range(len(part.faces))]
    bm = bmesh.new()
    try:
        verts = [bm.verts.new(co) for co in part.vertices]
        for indices in part.faces:
            bm.faces.new([verts[i] for i in indices])
        bm.normal_update()
        cut = bmesh.ops.bevel(bm, geom=list(bm.edges), offset=part.bevel,
                              segments=part.segments, affect="EDGES", clamp_overlap=True)
        for face in cut["faces"]:
            face.smooth = part.segments > 1
        bm.verts.index_update()
        return ([tuple(v.co) for v in bm.verts],
                [tuple(v.index for v in f.verts) for f in bm.faces],
                [f.smooth for f in bm.faces])
    finally:
        bm.free()


def bake_assembly(name, components, materials, bpy, bmesh):
    vertices, faces, smooth, owners = [], [], [], []
    for part in components:
        xyz, polygons, machining = bevelled_geometry(part, bmesh)
        start = len(vertices)
        vertices.extend(xyz)
        faces.extend(tuple(start+i for i in polygon) for polygon in polygons)
        smooth.extend(machining)
        owners.extend([part] * len(polygons))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    slots, indices, uvs = {}, [], []
    for polygon, part in zip(mesh.polygons, owners):
        normal = polygon.normal
        key = face_material(part, normal)
        if key not in slots:
            slots[key] = len(slots)
            mesh.materials.append(materials[key])
        indices.append(slots[key])
        for index in polygon.vertices:
            uvs.append(face_uv(part, vertices[index], normal))
    mesh.polygons.foreach_set("material_index", np.asarray(indices, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.asarray(smooth, dtype=np.bool_))
    layer = mesh.uv_layers.new(name="UVMap")
    layer.uv.foreach_set("vector", np.asarray(uvs, dtype=np.float32).ravel())
    mesh.update()
    mesh.calc_loop_triangles()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def verify_envelope(objects):
    xyz = np.array([tuple(obj.matrix_world @ v.co) for obj in objects for v in obj.data.vertices])
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    # Reflection on Blender Y reverses the endpoints of the Godot Z interval.
    godot_low = np.array((low[0],low[2],-high[1]))
    godot_high = np.array((high[0],high[2],-low[1]))
    triangles = sum(len(obj.data.loop_triangles) for obj in objects)
    for space, lo, hi in (("Blender",low,high), ("Godot",godot_low,godot_high)):
        print(f"C01 {space} XYZ (m): min {lo.round(5)}, max {hi.round(5)}, size {(hi-lo).round(5)}")
    print(f"C01 final triangulation: {triangles:,} triangles in {len(objects)} assemblies")
    if abs(low[2]) > .005 or np.any(np.abs(high-low-(4,.35,2.4)) > .03):
        raise ValueError("C01 fabrication envelope is outside tolerance")
    if not 12_000 <= triangles <= 45_000:
        raise ValueError(f"C01 triangle budget exceeded or underfilled: {triangles}")


def main():
    import bpy
    import bmesh

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    materials = material_library(bpy)
    objects = [bake_assembly(name, components, materials, bpy, bmesh)
               for name, components in make_parts().items()]
    bpy.context.view_layer.update()
    verify_envelope(objects)
    out_path = TARGET
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(out_path), export_format='GLB',
                                       export_apply=True, export_yup=True,
                                       export_materials='EXPORT', export_image_format='AUTO')
    if result != {"FINISHED"}:
        raise RuntimeError(f"GLB export returned {result}")
    print(f"C01 exported {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

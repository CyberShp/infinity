"""Bake the C05 steel, LED, glass and signage textures with system Python, Pillow and NumPy."""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _metal_noise(rng, nx, ny):
    """Smooth periodic value noise. nx and ny control the grain direction."""
    n = 1024
    lattice = rng.uniform(-1, 1, (ny, nx)).astype(np.float32)
    x = np.arange(n, dtype=np.float32) * nx / n
    y = np.arange(n, dtype=np.float32) * ny / n
    ix = x.astype(np.int32)
    iy = y.astype(np.int32)
    x -= ix
    y -= iy
    x *= x * (3 - 2 * x)
    y *= y * (3 - 2 * y)
    row = lattice[:, ix] * (1 - x) + lattice[:, (ix + 1) % nx] * x
    return row[iy] * (1 - y[:, None]) + row[(iy + 1) % ny] * y[:, None]


def _metal_saturate(values):
    return np.clip(values, 0, 1)


def _metal_ramp(values, low, high):
    t = _metal_saturate((values - low) / (high - low))
    return t * t * (3 - 2 * t)


def _metal_rgb(first, second, weight):
    return np.asarray(first, dtype=np.float32) * (1 - weight[..., None]) + np.asarray(
        second, dtype=np.float32) * weight[..., None]


def _metal_scuffs(rng, count, length):
    """Antialiased hairline tool marks, including marks crossing a tile boundary."""
    n = 1024
    scale = 2
    mask = Image.new('L', (n * scale, n * scale))
    draw = ImageDraw.Draw(mask)
    for _ in range(count):
        x, y = rng.uniform(0, n, 2)
        span = min(rng.exponential(length) + 1, 90)
        angle = rng.normal(-0.22, 0.72) if rng.random() < 0.79 else rng.uniform(0, math.tau)
        dx, dy = span * math.cos(angle), span * math.sin(angle)
        bow = rng.uniform(-0.035, 0.035) * span
        points = [(x, y), (x + dx * 0.44 - bow * math.sin(angle),
                            y + dy * 0.44 + bow * math.cos(angle)), (x + dx, y + dy)]
        tone = int(rng.uniform(70, 226))
        thickness = int(rng.choice([1, 1, 2, 2, 3]))
        us = [p[0] for p in points]
        vs = [p[1] for p in points]
        # A stroke landing on the seam must continue on the opposite side.
        shifts_x = [0] + ([n] if min(us) < 1 else []) + ([-n] if max(us) > n - 1 else [])
        shifts_y = [0] + ([n] if min(vs) < 1 else []) + ([-n] if max(vs) > n - 1 else [])
        for tx in shifts_x:
            for ty in shifts_y:
                xy = [(round((u + tx) * scale), round((v + ty) * scale)) for u, v in points]
                draw.line(xy, fill=tone, width=thickness)
    return np.asarray(mask.resize((n, n), Image.Resampling.LANCZOS), dtype=np.float32) / 255


def _metal_runoff(rng):
    """Residue around old washers and narrow, wandering mineral trails beneath them."""
    n = 1024
    staining = np.zeros((n, n), dtype=np.float32)
    washer = np.zeros_like(staining)
    for i in range(22):
        x, y = rng.integers(0, n, 2)
        radius = rng.uniform(3.6, 10)
        run = rng.uniform(24, 173)
        width = rng.uniform(1.5, 6)
        drift = rng.uniform(-3, 3)
        # Stamp locally and wrap the actual influence footprint at the boundaries.
        u = np.arange(-42, 43)
        v = np.arange(-40, int(run * 1.8) + 1)
        dx, dy = np.meshgrid(u, v)
        progress = np.maximum(dy, 0) / run
        bend = drift * progress + np.sin(progress * 8) * width * 0.30
        wet_width = width * (1.50 - 0.85 * np.minimum(progress, 1))
        streak = np.exp(-0.5 * ((dx - bend) / wet_width) ** 2)
        streak *= np.exp(-2.8 * progress) * (dy > 0) * _metal_saturate((1.5 - progress) * 3)
        strength = rng.uniform(0.35, 0.84)
        index = np.ix_((y + v) % n, (x + u) % n)
        staining[index] = np.maximum(staining[index], streak * strength)
        if i < 9:
            radial = np.sqrt(dx * dx + dy * dy)
            ring = np.exp(-0.5 * ((radial - radius) / max(1.2, radius * 0.22)) ** 2)
            ring += 0.50 * np.exp(-0.5 * (radial / (radius * 1.13)) ** 2)
            washer[index] = np.maximum(washer[index], ring * strength * 0.72)
    return staining, washer


def _metal_normals(height):
    # Central Sobel with periodic boundaries; PNG row numbers increase towards -V.
    right = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    down = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    dx = (np.roll(right, 1, axis=0) + 2 * right + np.roll(right, -1, axis=0)) / 8
    dy = (np.roll(down, 1, axis=1) + 2 * down + np.roll(down, -1, axis=1)) / 8
    xyz = np.stack((-dx, dy, np.ones_like(height)), axis=-1)
    xyz /= np.linalg.norm(xyz, axis=-1, keepdims=True)
    return (xyz + 1) * 127.5


def _metal_save(out_dir, family, albedo, rough, metallic, height):
    maps = {'albedo': albedo, 'roughness': rough * 255, 'metallic': metallic * 255,
            'normal': _metal_normals(height)}
    for purpose, data in maps.items():
        path = out_dir / f'{family}_{purpose}.png'
        Image.fromarray(np.rint(np.clip(data, 0, 255)).astype(np.uint8)).save(path)


def _metal_iron(out_dir, is_cabinet):
    rng = np.random.default_rng(50723 if is_cabinet else 98251)
    cloud = 0.45 * _metal_noise(rng, 5, 5) + 0.34 * _metal_noise(rng, 13, 13)
    cloud += 0.21 * _metal_noise(rng, 32, 32)
    freckles = _metal_noise(rng, 81, 81)
    grain = rng.normal(0, 1, (1024, 1024)).astype(np.float32)
    mottling = 0.57 * _metal_noise(rng, 22, 19) + 0.43 * _metal_noise(rng, 57, 57)
    runoff, ring = _metal_runoff(rng)
    scratches = _metal_scuffs(rng, 470 if is_cabinet else 680, 15 if is_cabinet else 29)
    scratches *= 0.58 + 0.42 * _metal_saturate(0.45 + 1.8 * _metal_noise(rng, 125, 125))
    # Wipe and abrasion open the oxide film. Rust grows in pits and retains moisture.
    brushed = _metal_noise(rng, 14 if is_cabinet else 7, 490)
    channel = _metal_noise(rng, 165, 8)
    patina = _metal_ramp(0.61 * cloud + 0.39 * mottling + 0.12 * freckles, -0.43, 0.51)
    pitting = _metal_ramp(0.54 * mottling + 0.37 * freckles + 0.115 * grain, 0.36, 0.69)
    oxide_seed = 0.75 * cloud + 0.29 * mottling + 0.12 * freckles + 0.08 * grain
    rust = _metal_ramp(oxide_seed + 0.42 * runoff + 0.38 * ring, 0.36, 0.67)
    rust *= 0.72 if is_cabinet else 0.41
    seep = _metal_saturate(runoff * (0.78 + 0.16 * channel) + ring * 0.45)
    oil = _metal_ramp(_metal_noise(rng, 8, 12) * 0.61 + 0.31 * mottling + channel * 0.16,
                      0.25, 0.81)
    if is_cabinet:
        metal = _metal_rgb((59, 63, 64), (84, 84, 80), patina)
        patinated = _metal_rgb((45, 46, 45), (64, 56, 48), patina)
        bright = (150, 148, 137)
        rough = 0.38 + 0.22 * patina
        metallic = 0.86 - 0.26 * patina
    else:
        metal = _metal_rgb((88, 95, 98), (124, 124, 116), patina)
        patinated = _metal_rgb((56, 58, 57), (79, 76, 68), patina)
        bright = (176, 173, 157)
        rough = 0.28 + 0.18 * patina
        metallic = 0.96 - 0.16 * patina
    tarnish = _metal_ramp(0.62 * mottling + 0.44 * cloud + 0.12 * freckles, -0.05, 0.53)
    metal = _metal_rgb(metal, patinated, tarnish * 0.75)
    rust_tone = _metal_rgb((73, 48, 34), (109, 78, 53), _metal_saturate(0.55 + freckles * 0.6))
    color = _metal_rgb(metal, rust_tone, rust)
    color = _metal_rgb(color, (35, 34, 31), seep * 0.67 + 0.14 * oil)
    color = _metal_rgb(color, bright, scratches * (0.84 - 0.28 * rust))
    color += (grain * 1.8 + mottling * 8 + freckles * 2.4 + brushed * 2 - pitting * 14)[..., None]
    rough += 0.05 * freckles + 0.018 * grain + 0.06 * tarnish + 0.40 * rust
    rough += 0.23 * pitting - 0.19 * oil - 0.56 * scratches + 0.047 * seep
    metallic -= 0.93 * rust + 0.25 * pitting + 0.20 * seep + 0.12 * tarnish
    metallic += 0.43 * scratches
    height = 0.20 * mottling + 0.14 * brushed + 0.08 * grain + 0.24 * freckles
    height += 0.54 * rust + 0.11 * ring - 0.85 * pitting - 1.00 * scratches
    _metal_save(out_dir, 'cabinet' if is_cabinet else 'steel', color,
                np.clip(rough, 0.16, 0.94), _metal_saturate(metallic), height)


def _metal_elastomer(out_dir):
    rng = np.random.default_rng(100597)
    grain = rng.normal(0, 1, (1024, 1024)).astype(np.float32)
    clouds = _metal_noise(rng, 11, 11)
    fine = _metal_noise(rng, 205, 205)
    dust = _metal_ramp(0.61 * clouds + 0.33 * _metal_noise(rng, 43, 43) + 0.16 * fine,
                      0.10, 0.72)
    abrasion = _metal_scuffs(rng, 620, 10)
    pores = _metal_ramp(0.54 * fine + 0.17 * grain, 0.40, 0.72)
    color = _metal_rgb((28, 30, 30), (55, 52, 46), dust)
    color += (grain * 1.4 + clouds * 4 + fine * 2 - pores * 5 + 14 * abrasion)[..., None]
    rough = 0.52 + 0.19 * dust + 0.040 * fine + 0.014 * grain + 0.065 * pores - 0.19 * abrasion
    height = 0.18 * fine + 0.08 * grain - 0.47 * pores - 0.36 * abrasion
    # Vulcanized rubber and adhering dust are both dielectrics.
    _metal_save(out_dir, 'rubber', color, _metal_saturate(rough), np.zeros_like(rough), height)


def generate_metal(out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    _metal_iron(out_dir, True)
    _metal_iron(out_dir, False)
    _metal_elastomer(out_dir)


def _c05_byte(values):
    return np.clip(np.rint(values), 0, 255).astype(np.uint8)


def _c05_sobel(height):
    # Pixels are stored top-down; the tangent-space V axis points up.
    p = np.pad(height.astype(np.float32), 1, mode='edge')
    dx = (p[:-2, 2:] + 2*p[1:-1, 2:] + p[2:, 2:]
          - p[:-2, :-2] - 2*p[1:-1, :-2] - p[2:, :-2]) / 8
    dy = (p[2:, :-2] + 2*p[2:, 1:-1] + p[2:, 2:]
          - p[:-2, :-2] - 2*p[:-2, 1:-1] - p[:-2, 2:]) / 8
    length = np.sqrt(1.0 + dx*dx + dy*dy)
    return _c05_byte(127.5 + 127.5*np.stack((-dx/length, dy/length, 1/length), axis=-1))


def _c05_save(directory, name, array):
    Image.fromarray(_c05_byte(array)).save(directory / (name + '.png'))


def _c05_font(size, latin=False):
    families = (('/System/Library/Fonts/Menlo.ttc',
                 '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf') if latin else
                ('/System/Library/Fonts/STHeiti Medium.ttc',
                 '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
                 '/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf'))
    for family in families:
        if Path(family).is_file():
            return ImageFont.truetype(family, size=size)
    raise FileNotFoundError('C05 signage needs a monospaced Latin and a Simplified Chinese font')


def _c05_cloud(size, rng, spacing):
    w, h = size
    low = rng.random((max(2, h//spacing + 1), max(2, w//spacing + 1)), dtype=np.float32)
    low = Image.fromarray(low)
    return np.asarray(low.resize(size, Image.Resampling.BICUBIC)).clip(0, 1)


def _c05_route_map(draw):
    # The junction at (258,247) is also the origin for the builder's animated locator.
    cool, warm = (102, 174, 174), (211, 153, 83)
    dim, quiet = (104, 127, 126), (70, 95, 93)
    draw.text((42, 24), 'B2', font=_c05_font(38, latin=True), fill=(177, 200, 186), anchor='lt')
    draw.text((108, 25), '线路示意', font=_c05_font(24), fill=cool, anchor='lt')
    draw.text((108, 54), 'LINE DIAGRAM', font=_c05_font(14, True), fill=dim, anchor='lt')
    draw.line((44, 82, 519, 82), fill=(46, 66, 63), width=2)
    north = [(63, 196), (121, 196), (160, 157), (209, 157), (237, 185),
             (237, 226), (258, 247), (322, 247), (359, 210), (428, 210), (467, 171), (503, 171)]
    south = [(83, 356), (143, 356), (188, 311), (194, 311), (258, 247),
             (289, 278), (289, 322), (327, 360), (417, 360), (453, 396), (500, 396)]
    branch = [(258, 247), (258, 162), (299, 121), (349, 121)]
    for points, color in ((branch, (119,101,70)), (north, warm), (south, cool)):
        draw.line(points, fill=color, width=5, joint='curve')
        for index in (0, -1):
            x, y = points[index]
            draw.rectangle((x-3, y-8, x+3, y+8), fill=color)
    for x, y, color in [(96,196,warm), (178,157,warm), (237,208,warm), (318,247,warm),
                        (393,210,warm), (110,356,cool), (175,324,cool), (289,308,cool),
                        (369,360,cool), (475,396,cool)]:
        draw.ellipse((x-5,y-5,x+5,y+5), fill=(10,19,20), outline=color, width=3)
    for pos, label in [((64, 169),'N01'), ((167, 127),'N03'), ((374, 181),'N08'),
                       ((455, 142),'北端'), ((76, 375),'南端'), ((351, 376),'S06')]:
        draw.text(pos, label, font=_c05_font(17), fill=dim, anchor='lt')
    draw.ellipse((242,231,274,263), fill=(18,27,26), outline=(227,181,109), width=3)
    draw.ellipse((251,240,265,254), fill=(247,207,133))
    draw.line([(269,234),(289,214),(289,202)], fill=(163,133,82), width=2)
    draw.text((274,164), '零号站', font=_c05_font(29), fill=(245,211,156), anchor='lt')
    draw.line((44, 435, 519, 435), fill=(46,66,63), width=2)
    for x, color, label in ((47,warm,'北线  N'), (259,cool,'南线  S')):
        draw.line((x,463,x+38,463), fill=color, width=4)
        draw.ellipse((x+14,459,x+22,467), outline=color, width=2, fill=(12,22,22))
        draw.text((x+50,451), label, fill=quiet if color == cool else dim, font=_c05_font(23), anchor='lt')


def _c05_display(directory):
    size = (2048, 512)
    rng = np.random.default_rng(513950)
    graphic = Image.new('RGB', size)
    d = ImageDraw.Draw(graphic)
    _c05_route_map(d)
    d.line((550,22,550,490), fill=(53,74,72), width=3)
    main_x = 596
    d.text((main_x, 25), '到站信息   /   ARRIVALS', fill=(118,149,144), font=_c05_font(24), anchor='lt')
    d.text((main_x-2, 82), 'B2  零号站台', fill=(255,229,187), font=_c05_font(146), anchor='lt')
    d.text((main_x, 264), '末班  停运', fill=(246,162,76), font=_c05_font(88), anchor='lt')
    # Real cabinet diagnostics use two independent indicators, one for each line relay.
    d.text((1690, 62), '运行监测', fill=(126,157,150), font=_c05_font(25), anchor='lt')
    d.line((1690,103,1987,103), fill=(67,87,82), width=2)
    for y, tag in ((149,'N'), (218,'S')):
        d.text((1692,y-11), tag, fill=(113,147,142), font=_c05_font(24,True), anchor='lt')
        d.line((1743,y,1966,y), fill=(75,100,95), width=2)
        for x in range(1746,1970,22):
            d.line((x,y+9,x,y+15), fill=(59,80,75), width=2)
        d.rectangle((1959,y-3,1966,y+3),fill=(163,125,75))
    d.text((1690,273), '继电器离线', fill=(136,128,97), font=_c05_font(22), anchor='lt')
    d.line((main_x,385,1987,385), fill=(72,96,90), width=2)
    d.line((main_x,385,654,385), fill=(158,149,105), width=4)
    d.text((main_x,424), '北线 / 南线  全线封控', fill=(174,198,180), font=_c05_font(53), anchor='lt')
    d.text((1543,429), '[ 异常停摆 ]', fill=(162,138,100), font=_c05_font(43), anchor='lt')

    graphic_data = np.asarray(graphic).astype(np.float32)
    y, x = np.ogrid[:size[1], :size[0]]
    # Surface-mounted LED pixels at 4px pitch with individual lenses and unlit black lands.
    radial = np.sqrt(((x % 4) - 1.5)**2 + ((y % 4) - 1.5)**2)
    lens = np.clip(1.95 - radial, 0, 1).astype(np.float32)
    bloom = np.asarray(graphic.filter(ImageFilter.GaussianBlur(2.6))).astype(np.float32)
    luminous = graphic_data*(.23 + .77*lens[:,:,None]) + .065*bloom
    luminous *= 1 - .07 * ((y%8)==7)[:,:,None]
    cloud = _c05_cloud(size,rng,112)
    fine = rng.normal(0, .85, (size[1],size[0])).astype(np.float32)
    level = 4.5*cloud + 2.4*lens + fine + 2.2*(x < 550)
    screen = np.array([8,14,15]) + level[:,:,None] + luminous*.83
    strong = np.max(graphic_data, axis=2) / 255.0
    _c05_save(directory, 'display_albedo', screen)
    _c05_save(directory, 'display_emission', luminous)
    _c05_save(directory, 'display_roughness', 101+12*cloud+7*fine-22*lens-9*strong)
    _c05_save(directory, 'display_metallic', 15+5*lens+6*cloud-5*strong)
    _c05_save(directory, 'display_normal', _c05_sobel(.25*lens + .025*fine))


def _c05_glass(directory):
    size = (2048,512)
    rng = np.random.default_rng(570112)
    y, x = np.ogrid[:size[1], :size[0]]
    edge_dist = np.minimum(np.minimum(x, size[0]-1-x), np.minimum(y, size[1]-1-y))
    edge = np.exp(-edge_dist/15)
    cloud = _c05_cloud(size, rng, 90)
    grain = rng.normal(0,1,edge.shape)
    # Partial overlapping arcs from wiping the glass, strongest underneath the bezel.
    wipe = np.zeros(edge.shape, np.float32)
    for cx,cy,rx,ry in ((125,339,480,290), (1714,25,530,350), (868,624,550,193)):
        r = np.sqrt(((x-cx)/rx)**2 + ((y-cy)/ry)**2)
        band = np.exp(-((r-1)/.12)**2)
        wipe = np.maximum(wipe, band * (.5 + .5*np.sin(r*110 + 7*cloud)))
    haze = np.clip(.4*edge + .28*cloud + .45*wipe,0,1)
    dust = np.where(rng.random(edge.shape) < (.002 + .012*edge), rng.random(edge.shape), 0)
    # A single old corner impact. Radial fractures are kinked, linked by incomplete arcs.
    breakage = Image.new('L',size)
    crack_draw = ImageDraw.Draw(breakage)
    impact = np.array((2025.,470.))
    ray_points = []
    ray_angles = np.array((167.,189.,210.,231.,259.,282.,315.,342.,22.,83.))
    for angle in ray_angles:
        direction = np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
        side = np.array([-direction[1],direction[0]])
        length = rng.uniform(76,120) if direction[0]<0 else rng.uniform(24,57)
        points = [impact]
        for t in (.15,.32,.54,.77,1.):
            points.append(impact + direction*t*length + side*rng.uniform(-5,5)*t)
        ray_points.append(points)
        crack_draw.line([tuple(p) for p in points], fill=int(rng.integers(110,180)), width=1)
    for i in range(len(ray_points)):
        for j in (1,2,3):
            if rng.random()<.26:
                continue
            a, b = ray_points[i][j], ray_points[(i+1)%len(ray_points)][j]
            mid = (a+b)*.5 + rng.uniform(-2.5,2.5,2)
            crack_draw.line([tuple(a), tuple(mid), tuple(b)],fill=int(rng.integers(52,122)),width=1)
    fracture = np.asarray(breakage).astype(np.float32)/255
    height = -.72*fracture + .07*dust + .006*grain
    surface = 3.5*grain + 17*cloud + 9*wipe + 81*fracture + 28*dust
    color = _c05_byte(np.array([35,52,53]) + surface[:,:,None])
    alpha = _c05_byte(12 + 19*haze + 69*fracture + 31*dust)
    _c05_save(directory, 'glass_albedo', np.dstack((color,alpha)))
    _c05_save(directory, 'glass_alpha', alpha)
    _c05_save(directory, 'glass_roughness', np.clip(21 + 18*haze + grain*.7 + 27*fracture + 7*dust,21,45))
    _c05_save(directory, 'glass_normal', _c05_sobel(height))


def _c05_plates(directory):
    # One sheet for two steel plaques. Keep 8+ texels of bleed outside their UV rectangles.
    size = (2048,1024)
    rng = np.random.default_rng(112405)
    w,h = size
    ink = Image.new('L',size)
    header = Image.new('L',size)
    service = Image.new('L',size)
    rule = Image.new('L',size)
    hd = ImageDraw.Draw(header)
    rd = ImageDraw.Draw(rule)
    lettering = 'B2 零号站台 · STATION ZERO'
    font = _c05_font(62)
    tracking = 6
    advance = [float(font.getlength(c)) for c in lettering]
    left = 1024 - (sum(advance)+tracking*(len(lettering)-1))/2
    # Keep all glyphs on one baseline regardless of their individual ascenders.
    for char, width in zip(lettering,advance):
        hd.text((round(left),100),char, fill=255, font=font, anchor='ls')
        left += width+tracking
    for xa,xb in ((102,369),(1678,1946)):
        rd.line((xa,76,xb,76),fill=159,width=2)
        rd.line((xa,72,xa,80),fill=145,width=2)
        rd.line((xb,72,xb,80),fill=145,width=2)
    sd = ImageDraw.Draw(service)
    kd = ImageDraw.Draw(ink)
    rd.rounded_rectangle((78,270,1009,641),radius=9,outline=230,width=4)
    sd.line([(115,477),(195,336),(276,477),(115,477)],fill=255,width=9,joint='curve')
    sd.polygon([(191,367),(218,367),(198,404),(215,404),(177,456),(186,418),(172,418)],fill=255)
    sd.text((319,315),'检修前断电',fill=250,font=_c05_font(72),anchor='lt')
    sd.text((322,418),'ISOLATE BEFORE SERVICE',fill=245,font=_c05_font(36,True),anchor='lt')
    rd.line((111,498,976,498),fill=210,width=3)
    kd.text((112,528),'B2  /  到站显示器',fill=245,font=_c05_font(37),anchor='lt')
    kd.text((114,590),'CABINET  C05',fill=225,font=_c05_font(25,True),anchor='lt')
    kd.text((712,589),'24 V  DC',fill=225,font=_c05_font(25,True),anchor='lt')

    header_mask = np.asarray(header).astype(np.float32)/255
    service_mask = np.asarray(service).astype(np.float32)/255
    ink_mask = np.asarray(ink).astype(np.float32)/255
    rule_mask = np.asarray(rule).astype(np.float32)/255
    grain = rng.normal(0,1,(h,w)).astype(np.float32)
    cloud = _c05_cloud(size,rng,43)
    # Long horizontal brush marks; vary length and density from one pass to the next.
    brush = np.asarray(Image.fromarray(rng.random((h,w//19),dtype=np.float32))
                       .resize(size, Image.Resampling.BILINEAR)) - .5
    brite = (6*grain + 13*brush + 13*(cloud-.5))
    steel = np.array([43,51,50]) + brite[:,:,None]
    erosion = np.clip(.92 + .075*grain + .08*(cloud-.5),.4,1)
    for mask,color in ((rule_mask,(108,112,96)),(service_mask,(205,165,92)),
                       (ink_mask,(162,172,150)),(header_mask,(192,220,211))):
        weight = (mask*erosion)[:,:,None]
        steel = steel*(1-weight) + np.array(color)*weight
    coverage = np.maximum.reduce([header_mask,service_mask,ink_mask,rule_mask])
    # The header has an etched groove and translucent inlay; warning strokes are screen printed.
    elevation = .035*grain + .11*brush - .84*header_mask + .18*(service_mask+ink_mask+rule_mask)
    emissions = header_mask[:,:,None]*np.array([120,167,159])
    maps = dict(albedo=steel, emission=emissions, metallic=183+14*brush-145*coverage,
                roughness=111+13*grain+17*cloud+19*coverage, normal=_c05_sobel(elevation))
    # Empty portions of the atlas compress to a few bytes, while gutters remain fully textured.
    for name, values in maps.items():
        img = Image.fromarray(_c05_byte(values))
        blank = Image.new(img.mode,size, (128,128,255) if name=='normal' else 0)
        for rectangle in ((32,2,2016,150),(32,224,1056,688)):
            blank.paste(img.crop(rectangle),rectangle[:2])
        blank.save(directory / ('plates_' + name + '.png'))


def generate_c05_artwork(output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True,exist_ok=True)
    _c05_display(directory)
    _c05_glass(directory)
    _c05_plates(directory)


def main():
    output_dir = Path(__file__).resolve().parent / "textures" / "C05_overhead_sign"
    generate_metal(output_dir)
    generate_c05_artwork(output_dir)
    pbr = ("albedo", "roughness", "metallic", "normal")
    sets = (
        (("cabinet", "steel", "rubber"), (1024, 1024), pbr),
        (("display",), (2048, 512), (*pbr, "emission")),
        (("plates",), (2048, 1024), (*pbr, "emission")),
        (("glass",), (2048, 512), ("albedo", "alpha", "roughness", "normal")),
    )
    count = 0
    for families, size, maps in sets:
        for family in families:
            for purpose in maps:
                path = output_dir / f"{family}_{purpose}.png"
                with Image.open(path) as texture:
                    if texture.format != "PNG" or texture.size != size:
                        raise ValueError(f"Unexpected texture format or dimensions: {path}")
                    texture.load()
                count += 1
    print(f"Generated and decoded {count} PNG textures in {output_dir}")


if __name__ == "__main__":
    main()

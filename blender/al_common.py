"""Aerolith — shared helpers, terrain functions, materials and geometry utilities.

Coordinates are in metres, +Z up. Camera looks roughly from +X/-Y toward the island.
"""
import bpy
import bmesh
import math
import random
from math import sin, cos, pi, radians, sqrt, atan2, exp
from mathutils import Vector, Matrix, Euler, noise

# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------

def s2l(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(hexstr):
    h = hexstr.lstrip('#')
    return (s2l(int(h[0:2], 16)), s2l(int(h[2:4], 16)), s2l(int(h[4:6], 16)))


def rgba(hexstr, a=1.0):
    r, g, b = rgb(hexstr)
    return (r, g, b, a)


# ---------------------------------------------------------------------------
# Deterministic noise helpers
# ---------------------------------------------------------------------------

def fbm(x, y, z=0.0, octaves=4, seed=0.0, lac=2.0, gain=0.5):
    amp, freq, tot, norm = 1.0, 1.0, 0.0, 0.0
    for _ in range(octaves):
        tot += amp * noise.noise(Vector((x * freq + seed * 11.31, y * freq - seed * 7.77, z * freq + seed * 3.19)))
        norm += amp
        amp *= gain
        freq *= lac
    return tot / norm


# ---------------------------------------------------------------------------
# Collections
# ---------------------------------------------------------------------------

def get_coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def link_obj(ob, coll):
    coll.objects.link(ob)
    return ob


def add_empty(name, loc, coll, parent=None, rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = 0.5
    ob.location = loc
    ob.rotation_euler = rot
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


# ---------------------------------------------------------------------------
# Mesh / object helpers
# ---------------------------------------------------------------------------

def obj_from_bm(name, bm, mat, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1),
                smooth=False, sharp_angle=None, materials=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if materials:
        for m in materials:
            me.materials.append(m)
    elif mat is not None:
        me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
        if sharp_angle is not None:
            me.set_sharp_from_angle(angle=radians(sharp_angle))
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def add_bevel(ob, width=0.04, segments=2, angle=40):
    m = ob.modifiers.new('Bevel', 'BEVEL')
    m.width = width
    m.segments = segments
    m.limit_method = 'ANGLE'
    m.angle_limit = radians(angle)
    return m


def mesh_from_faces(name, verts, faces, mat, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False,
                    materials=None, material_indices=None, sharp_angle=None, scale=(1, 1, 1)):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if materials:
        for m in materials:
            me.materials.append(m)
    elif mat is not None:
        me.materials.append(mat)
    if material_indices is not None:
        for p, mi in zip(me.polygons, material_indices):
            p.material_index = mi
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
        if sharp_angle is not None:
            me.set_sharp_from_angle(angle=radians(sharp_angle))
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def bm_ico(radius=1.0, subdiv=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    return bm


def bm_uvsphere(radius=1.0, u=24, v=14):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=radius)
    return bm


def bm_cone(r1, r2, depth, segments=24, cap=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segments,
                          radius1=max(r1, 1e-5), radius2=max(r2, 1e-5), depth=depth)
    return bm


def add_cyl(name, r1, r2, depth, loc, mat, coll, parent=None, seg=28, rot=(0, 0, 0), bevel=0.0,
            smooth=True, cap=True, scale=(1, 1, 1)):
    bm = bm_cone(r1, r2, depth, seg, cap)
    ob = obj_from_bm(name, bm, mat, coll, parent=parent, loc=loc, rot=rot, scale=scale,
                     smooth=smooth, sharp_angle=50 if smooth else None)
    if bevel > 0:
        add_bevel(ob, bevel, 2, 40)
    return ob


def add_sphere(name, radius, loc, mat, coll, parent=None, subdiv=2, scale=(1, 1, 1), rot=(0, 0, 0),
               smooth=True):
    bm = bm_ico(radius, subdiv)
    return obj_from_bm(name, bm, mat, coll, parent=parent, loc=loc, rot=rot, scale=scale, smooth=smooth)


def add_uvsphere(name, radius, loc, mat, coll, parent=None, u=24, v=14, scale=(1, 1, 1), rot=(0, 0, 0),
                 smooth=True):
    bm = bm_uvsphere(radius, u, v)
    return obj_from_bm(name, bm, mat, coll, parent=parent, loc=loc, rot=rot, scale=scale, smooth=smooth)


def add_box(name, size, loc, mat, coll, parent=None, rot=(0, 0, 0), bevel=0.04, smooth=False, seg=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = obj_from_bm(name, bm, mat, coll, parent=parent, loc=loc, rot=rot, smooth=smooth)
    if bevel > 0:
        add_bevel(ob, bevel, seg, 40)
    return ob


def add_rod(name, p1, p2, radius, mat, coll, parent=None, seg=10, r2=None):
    """Cylinder between two world/local points (same space as parent)."""
    p1 = Vector(p1)
    p2 = Vector(p2)
    d = p2 - p1
    L = d.length
    if L < 1e-6:
        return None
    mid = (p1 + p2) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm = bm_cone(radius, radius if r2 is None else r2, L, seg)
    return obj_from_bm(name, bm, mat, coll, parent=parent, loc=mid, rot=q.to_euler(), smooth=True,
                       sharp_angle=50)


def make_torus_verts_faces(major, minor, mseg=48, sseg=10):
    verts, faces = [], []
    for i in range(mseg):
        a = 2 * pi * i / mseg
        ca, sa = cos(a), sin(a)
        for j in range(sseg):
            b = 2 * pi * j / sseg
            r = major + minor * cos(b)
            verts.append((r * ca, r * sa, minor * sin(b)))
    for i in range(mseg):
        for j in range(sseg):
            a = i * sseg + j
            b = ((i + 1) % mseg) * sseg + j
            c = ((i + 1) % mseg) * sseg + (j + 1) % sseg
            d = i * sseg + (j + 1) % sseg
            faces.append((a, b, c, d))
    return verts, faces


def add_torus(name, major, minor, loc, mat, coll, parent=None, rot=(0, 0, 0), scale=(1, 1, 1),
              mseg=48, sseg=10, smooth=True):
    v, f = make_torus_verts_faces(major, minor, mseg, sseg)
    return mesh_from_faces(name, v, f, mat, coll, parent=parent, loc=loc, rot=rot, scale=scale,
                           smooth=smooth, sharp_angle=80 if smooth else None)


def add_curve_tube(name, points, radius, mat, coll, parent=None, radii=None, resolution=2):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = 12
    cu.bevel_depth = radius
    cu.bevel_resolution = resolution
    cu.use_fill_caps = True
    sp = cu.splines.new('NURBS')
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
        if radii:
            sp.points[i].radius = radii[i]
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(points))
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    cu.materials.append(mat)
    return ob


# ---------------------------------------------------------------------------
# Terrain: island shape, heights and river
# ---------------------------------------------------------------------------
RX, RY = 10.6, 8.2
TH_LIP = -1.975            # angle of the waterfall lip (front-left)
HOUSE_XY = (-3.0, 1.6)
HOUSE_Z = 1.62
WELL_XY = (1.45, -3.25)
WELL_Z = 0.56
STAIR_TOP_XY = (5.35, -3.95)
STAIR_TOP_Z = 0.72
POND_XY = (-0.25, 2.45)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3 - 2 * t)


def gauss(x, r):
    return exp(-(x / r) ** 2)


def edge_factor(theta):
    return (1.0 + 0.070 * sin(3 * theta + 0.4) + 0.045 * sin(5 * theta + 1.2)
            + 0.028 * sin(8 * theta + 2.1) + 0.018 * sin(13 * theta + 0.7))


def edge_xy(theta, u=1.0):
    r = edge_factor(theta) * u
    return (r * cos(theta) * RX, r * sin(theta) * RY)


def polar_u(x, y):
    """Normalised radial coordinate: <1 inside the island edge."""
    th = atan2(y / RY, x / RX)
    r = sqrt((x / RX) ** 2 + (y / RY) ** 2)
    return r / edge_factor(th), th


def inside(x, y, margin=0.94):
    u, _ = polar_u(x, y)
    return u < margin


# ---- river path -----------------------------------------------------------

OUTLET = edge_xy(TH_LIP, 0.988)
RIVER_CTRL = [POND_XY, (-0.75, 1.25), (-1.45, 0.05), (-1.85, -1.25), (-1.52, -2.55),
              (-2.0, -3.95), (-2.72, -5.35), OUTLET]


def catmull_rom(pts, per_seg=10):
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = Vector(pts[max(i - 1, 0)])
        p1 = Vector(pts[i])
        p2 = Vector(pts[i + 1])
        p3 = Vector(pts[min(i + 2, n - 1)])
        for j in range(per_seg):
            t = j / per_seg
            t2, t3 = t * t, t * t * t
            p = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                       + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append((p.x, p.y))
    out.append(tuple(pts[-1]))
    return out


RIVER_2D = catmull_rom(RIVER_CTRL, 10)
RIVER_N = len(RIVER_2D) - 1


def river_width(t):
    return 0.42 + 0.18 * sin(pi * clamp(t)) + 0.30 * (clamp(t) ** 2.4)


def river_at(t):
    """Position and tangent at normalised t in [0,1]."""
    f = clamp(t) * RIVER_N
    i = min(int(f), RIVER_N - 1)
    ft = f - i
    a, b = RIVER_2D[i], RIVER_2D[i + 1]
    x = lerp(a[0], b[0], ft)
    y = lerp(a[1], b[1], ft)
    a0 = RIVER_2D[max(i - 1, 0)]
    b0 = RIVER_2D[min(i + 2, RIVER_N)]
    tx, ty = b0[0] - a0[0], b0[1] - a0[1]
    tl = sqrt(tx * tx + ty * ty) or 1.0
    return Vector((x, y, 0.0)), Vector((tx / tl, ty / tl, 0.0)), 1.0 / RIVER_N


def nearest_river(x, y):
    best = None
    for i, (px, py) in enumerate(RIVER_2D):
        d2 = (x - px) ** 2 + (y - py) ** 2
        if best is None or d2 < best[0]:
            best = (d2, i / RIVER_N)
    return sqrt(best[0]), best[1]


def base_height(x, y):
    h = 0.60 + 0.50 * fbm(x * 0.34, y * 0.34, 0.3, 4, 1.0) + 0.28 * fbm(x * 1.05, y * 1.05, 0.7, 3, 2.0)
    h += 0.92 * gauss(x - (-2.9), 2.35) * gauss(y - 1.7, 2.25)          # Lantern House knoll
    h += 0.50 * gauss(x - 4.1, 2.7) * gauss(y - 1.3, 2.7)               # orchard rise
    h += 0.88 * gauss(x - 0.5, 4.3) * gauss(y - 5.2, 2.1)               # back ridge
    h += 0.38 * gauss(x - (-5.2), 2.4) * gauss(y - (-2.6), 2.8)         # west shoulder
    # flat building pads
    spots = [(HOUSE_XY[0], HOUSE_XY[1], 3.0, HOUSE_Z),
             (WELL_XY[0], WELL_XY[1], 3.0, WELL_Z),
             (STAIR_TOP_XY[0], STAIR_TOP_XY[1], 1.5, STAIR_TOP_Z)]
    for cx, cy, r, zt in spots:
        d = sqrt((x - cx) ** 2 + (y - cy) ** 2)
        w = 1.0 - smoothstep(0.52 * r, 1.12 * r, d)
        h = lerp(h, zt, w)
    return h


def top_height(x, y):
    h = base_height(x, y)
    # pond basin
    dp = sqrt((x - POND_XY[0]) ** 2 + ((y - POND_XY[1]) * 1.1) ** 2)
    h -= 0.30 * (1.0 - smoothstep(0.55, 1.55, dp))
    # river channel
    d, t = nearest_river(x, y)
    w = river_width(t) * 2.1
    h -= 0.31 * (1.0 - smoothstep(w * 0.15, w, d))
    return h


def ground(x, y):
    return top_height(x, y)


# Island underside profile: (scale relative to edge, depth below local rim)
BODY_PROFILE = [(1.030, 0.16), (1.050, 0.55), (1.025, 1.15), (0.970, 1.95), (0.895, 2.85),
                (0.795, 3.75), (0.680, 4.65), (0.550, 5.55), (0.410, 6.45), (0.270, 7.25),
                (0.140, 7.95), (0.045, 8.45)]


def body_scale_at_depth(depth):
    prev_d, prev_s = 0.0, BODY_PROFILE[0][0]
    for s, d in BODY_PROFILE:
        if depth <= d:
            t = (depth - prev_d) / max(1e-5, d - prev_d)
            return lerp(prev_s, s, clamp(t))
        prev_d, prev_s = d, s
    return BODY_PROFILE[-1][0]


# ---- footpath -------------------------------------------------------------
FOOTPATH = [(-1.72, -0.55), (-1.95, -1.20), (-1.50, -2.05), (-0.55, -2.62), (0.45, -2.98), (1.05, -3.25)]


def dist_to_polyline(x, y, pts):
    best = 1e9
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        vx, vy = bx - ax, by - ay
        l2 = vx * vx + vy * vy
        tt = clamp(((x - ax) * vx + (y - ay) * vy) / l2) if l2 > 0 else 0
        dx, dy = x - (ax + vx * tt), y - (ay + vy * tt)
        best = min(best, sqrt(dx * dx + dy * dy))
    return best


def path_point(t):
    """Smooth-ish point along the footpath polyline."""
    lens = []
    for i in range(len(FOOTPATH) - 1):
        lens.append(math.dist(FOOTPATH[i], FOOTPATH[i + 1]))
    total = sum(lens)
    dist = clamp(t) * total
    for i, L in enumerate(lens):
        if dist <= L or i == len(lens) - 1:
            ft = clamp(dist / L)
            a, b = FOOTPATH[i], FOOTPATH[i + 1]
            return (lerp(a[0], b[0], ft), lerp(a[1], b[1], ft))
        dist -= L
    return FOOTPATH[-1]


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    return m, nt, bsdf


def simple_mat(name, base, rough=0.6, metal=0.0, emission=None, emit_strength=0.0, alpha=1.0,
               transmission=0.0, coat=0.0, sheen=0.0, ior=1.45, spec=0.5):
    m, nt, b = _new_mat(name)
    b.inputs['Base Color'].default_value = rgba(base) if isinstance(base, str) else base
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['IOR'].default_value = ior
    b.inputs['Alpha'].default_value = alpha
    b.inputs['Transmission Weight'].default_value = transmission
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = 0.08
    b.inputs['Sheen Weight'].default_value = sheen
    b.inputs['Specular IOR Level'].default_value = spec
    if emission is not None:
        b.inputs['Emission Color'].default_value = rgba(emission) if isinstance(emission, str) else emission
        b.inputs['Emission Strength'].default_value = emit_strength
    m.diffuse_color = rgba(base) if isinstance(base, str) else base
    return m


def ramp(nt, stops, interp='LINEAR'):
    n = nt.nodes.new('ShaderNodeValToRGB')
    cr = n.color_ramp
    cr.interpolation = interp
    while len(cr.elements) > 2:
        cr.elements.remove(cr.elements[-1])
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = rgba(stops[0][1]) if isinstance(stops[0][1], str) else stops[0][1]
    cr.elements[1].position = stops[1][0]
    cr.elements[1].color = rgba(stops[1][1]) if isinstance(stops[1][1], str) else stops[1][1]
    for pos, col in stops[2:]:
        e = cr.elements.new(pos)
        e.color = rgba(col) if isinstance(col, str) else col
    return n


def mix_rgb(nt, blend='MIX', fac=0.5, a=None, b=None, clamp_fac=False):
    n = nt.nodes.new('ShaderNodeMixRGB')
    n.blend_type = blend
    n.inputs['Fac'].default_value = fac
    n.use_clamp = clamp_fac
    if a is not None:
        n.inputs['Color1'].default_value = rgba(a) if isinstance(a, str) else a
    if b is not None:
        n.inputs['Color2'].default_value = rgba(b) if isinstance(b, str) else b
    return n


def build_materials():
    """Create all materials and return a dict of them."""
    M = {}
    # --- rock ---------------------------------------------------------------
    m, nt, b = _new_mat('Rock_Cliff')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 1.55
    n1.inputs['Detail'].default_value = 8.0
    n1.inputs['Roughness'].default_value = 0.62
    n1.inputs['Distortion'].default_value = 0.35
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.24, '#18282C'), (0.40, '#2F4345'), (0.54, '#4C5E59'), (0.66, '#7D7C6D'), (0.80, '#AE9677')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    w = nt.nodes.new('ShaderNodeTexWave')
    w.wave_type = 'BANDS'
    w.bands_direction = 'Z'
    w.wave_profile = 'SIN'
    w.inputs['Scale'].default_value = 2.2
    w.inputs['Distortion'].default_value = 7.5
    w.inputs['Detail'].default_value = 3.0
    w.inputs['Detail Scale'].default_value = 1.6
    nt.links.new(tc.outputs['Object'], w.inputs['Vector'])
    r2 = ramp(nt, [(0.18, '#3B3B38'), (0.46, '#A09A8C'), (0.72, '#D9CDB8')])
    nt.links.new(w.outputs['Fac'], r2.inputs['Fac'])
    mx = mix_rgb(nt, 'MULTIPLY', 0.55)
    nt.links.new(r1.outputs['Color'], mx.inputs['Color1'])
    nt.links.new(r2.outputs['Color'], mx.inputs['Color2'])
    nt.links.new(mx.outputs['Color'], b.inputs['Base Color'])
    nb = nt.nodes.new('ShaderNodeTexNoise')
    nb.inputs['Scale'].default_value = 5.5
    nb.inputs['Detail'].default_value = 8.0
    nb.inputs['Roughness'].default_value = 0.66
    nt.links.new(tc.outputs['Object'], nb.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.45
    bump.inputs['Distance'].default_value = 0.22
    nt.links.new(nb.outputs['Fac'], bump.inputs['Height'])
    # second bigger bump for chunky silhouette shading
    nb2 = nt.nodes.new('ShaderNodeTexNoise')
    nb2.inputs['Scale'].default_value = 1.2
    nb2.inputs['Detail'].default_value = 4.0
    nt.links.new(tc.outputs['Object'], nb2.inputs['Vector'])
    bump2 = nt.nodes.new('ShaderNodeBump')
    bump2.inputs['Strength'].default_value = 0.35
    bump2.inputs['Distance'].default_value = 0.35
    nt.links.new(nb2.outputs['Fac'], bump2.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bump2.inputs['Normal'])
    nt.links.new(bump2.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.88
    b.inputs['Specular IOR Level'].default_value = 0.32
    M['rock'] = m

    # --- soil ---------------------------------------------------------------
    m, nt, b = _new_mat('Earth_Edge')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 3.2
    n1.inputs['Detail'].default_value = 6.0
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.25, '#3A2A1F'), (0.5, '#5A4030'), (0.75, '#84654A')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.5
    bump.inputs['Distance'].default_value = 0.12
    nt.links.new(n1.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.93
    M['soil'] = m

    # --- grass --------------------------------------------------------------
    m, nt, b = _new_mat('Grass_Meadow')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 1.35
    n1.inputs['Detail'].default_value = 7.0
    n1.inputs['Roughness'].default_value = 0.62
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.24, '#20462C'), (0.42, '#3A6438'), (0.56, '#5A8343'), (0.70, '#82A04E'), (0.84, '#B0AB5C')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    nb = nt.nodes.new('ShaderNodeTexNoise')
    nb.inputs['Scale'].default_value = 16.0
    nb.inputs['Detail'].default_value = 6.0
    nb.inputs['Roughness'].default_value = 0.7
    nt.links.new(tc.outputs['Object'], nb.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.35
    bump.inputs['Distance'].default_value = 0.08
    nt.links.new(nb.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.93
    b.inputs['Sheen Weight'].default_value = 0.25
    b.inputs['Specular IOR Level'].default_value = 0.25
    M['grass'] = m

    # --- path stone ---------------------------------------------------------
    m, nt, b = _new_mat('Stone_Path')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 3.5
    n1.inputs['Detail'].default_value = 6.0
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.28, '#8D816B'), (0.5, '#B7AB90'), (0.72, '#D5C9AF')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    nb = nt.nodes.new('ShaderNodeTexNoise')
    nb.inputs['Scale'].default_value = 12.0
    nb.inputs['Detail'].default_value = 5.0
    nt.links.new(tc.outputs['Object'], nb.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.4
    bump.inputs['Distance'].default_value = 0.06
    nt.links.new(nb.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.86
    M['stone'] = m

    # --- plaster ------------------------------------------------------------
    m, nt, b = _new_mat('Plaster_Warm')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 2.6
    n1.inputs['Detail'].default_value = 5.0
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.28, '#D8C09A'), (0.52, '#EBD9B8'), (0.78, '#F5E8D0')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.18
    bump.inputs['Distance'].default_value = 0.05
    nt.links.new(n1.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.84
    M['plaster'] = m

    # --- roof patina --------------------------------------------------------
    m, nt, b = _new_mat('Roof_Patina')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 4.5
    n1.inputs['Detail'].default_value = 5.0
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.30, '#143638'), (0.5, '#1F5050'), (0.72, '#317069')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    w = nt.nodes.new('ShaderNodeTexWave')
    w.wave_type = 'BANDS'
    w.bands_direction = 'Z'
    w.inputs['Scale'].default_value = 12.0
    w.inputs['Distortion'].default_value = 1.5
    nt.links.new(tc.outputs['Object'], w.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.3
    bump.inputs['Distance'].default_value = 0.05
    nt.links.new(w.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Metallic'].default_value = 0.35
    b.inputs['Roughness'].default_value = 0.36
    b.inputs['Coat Weight'].default_value = 0.2
    M['roof'] = m

    # --- wood ---------------------------------------------------------------
    m, nt, b = _new_mat('Wood_Dark')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 4.0
    n1.inputs['Detail'].default_value = 6.0
    n1.inputs['Distortion'].default_value = 1.2
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.25, '#2C1D15'), (0.5, '#4B3121'), (0.75, '#6F4B32')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.35
    bump.inputs['Distance'].default_value = 0.04
    nt.links.new(n1.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.78
    M['wood'] = m

    m, nt, b = _new_mat('Wood_Light')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 5.0
    n1.inputs['Detail'].default_value = 6.0
    n1.inputs['Distortion'].default_value = 1.4
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.25, '#7C5C3D'), (0.5, '#A88358'), (0.75, '#C7A678')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.3
    bump.inputs['Distance'].default_value = 0.04
    nt.links.new(n1.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.72
    M['wood_light'] = m

    # --- metals and plain materials ----------------------------------------
    M['brass'] = simple_mat('Brass', '#D8A24A', rough=0.24, metal=1.0)
    M['brass_dark'] = simple_mat('Brass_Aged', '#9C7437', rough=0.38, metal=1.0)
    M['iron'] = simple_mat('Iron_Dark', '#1A2324', rough=0.42, metal=0.75)
    M['iron_teal'] = simple_mat('Iron_Teal', '#1F4B4B', rough=0.4, metal=0.6)
    M['cream'] = simple_mat('Canvas_Cream', '#EFE2C8', rough=0.75)
    M['orange'] = simple_mat('Signal_Apricot', '#E98A4E', rough=0.7)
    M['red'] = simple_mat('Berries', '#C7402E', rough=0.45)
    M['gold_fruit'] = simple_mat('Pears', '#E2B04A', rough=0.5)
    M['glass'] = simple_mat('Glass_Lantern', '#BFE3DD', rough=0.04, alpha=0.24, coat=0.8, ior=1.45, spec=0.8)
    M['glass'].surface_render_method = 'BLENDED'

    M['window'] = simple_mat('Window_Glow', '#FFC46B', rough=0.35, emission='#FFB55A', emit_strength=3.2)
    M['lamp'] = simple_mat('Lantern_Core', '#FFF0C8', rough=0.25, emission='#FFE0A0', emit_strength=18.0)
    M['lantern'] = simple_mat('Lantern_String', '#FFC069', rough=0.3, emission='#FFAE55', emit_strength=9.0)
    M['core'] = simple_mat('Star_Core', '#C8FFF8', rough=0.15, emission='#7FF1EE', emit_strength=7.0)
    M['crystal'] = simple_mat('Crystal_Glow', '#4CD9D6', rough=0.12, metal=0.0, emission='#3DD8DE', emit_strength=2.2,
                              transmission=0.3, coat=0.6)
    M['spark'] = simple_mat('Spark', '#FFF3C4', rough=0.2, emission='#FFE6A8', emit_strength=14.0)

    # --- water --------------------------------------------------------------
    m, nt, b = _new_mat('Water_Stream')
    b.inputs['Base Color'].default_value = rgba('#2E8794')
    b.inputs['Roughness'].default_value = 0.06
    b.inputs['Transmission Weight'].default_value = 0.25
    b.inputs['Coat Weight'].default_value = 0.8
    b.inputs['IOR'].default_value = 1.33
    b.inputs['Emission Color'].default_value = rgba('#3DB8C0')
    b.inputs['Emission Strength'].default_value = 0.22
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nb = nt.nodes.new('ShaderNodeTexNoise')
    nb.inputs['Scale'].default_value = 5.0
    nb.inputs['Detail'].default_value = 4.0
    nb.inputs['Roughness'].default_value = 0.55
    nt.links.new(tc.outputs['Object'], nb.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.28
    bump.inputs['Distance'].default_value = 0.05
    nt.links.new(nb.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    M['water'] = m

    m, nt, b = _new_mat('Water_Well')
    b.inputs['Base Color'].default_value = rgba('#38C6CC')
    b.inputs['Roughness'].default_value = 0.06
    b.inputs['Coat Weight'].default_value = 0.9
    b.inputs['Emission Color'].default_value = rgba('#52E1E4')
    b.inputs['Emission Strength'].default_value = 1.2
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nb = nt.nodes.new('ShaderNodeTexNoise')
    nb.inputs['Scale'].default_value = 6.0
    nb.inputs['Detail'].default_value = 3.0
    nt.links.new(tc.outputs['Object'], nb.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.35
    bump.inputs['Distance'].default_value = 0.06
    nt.links.new(nb.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    M['water_well'] = m

    m, nt, b = _new_mat('Waterfall')
    b.inputs['Base Color'].default_value = rgba('#A8ECF0')
    b.inputs['Roughness'].default_value = 0.12
    b.inputs['Transmission Weight'].default_value = 0.2
    b.inputs['Emission Color'].default_value = rgba('#BFF6F7')
    b.inputs['Emission Strength'].default_value = 0.75
    b.inputs['Coat Weight'].default_value = 0.6
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (2.4, 2.4, 0.55)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nb = nt.nodes.new('ShaderNodeTexNoise')
    nb.inputs['Scale'].default_value = 2.6
    nb.inputs['Detail'].default_value = 5.0
    nb.inputs['Roughness'].default_value = 0.58
    nb.inputs['Distortion'].default_value = 1.8
    nt.links.new(mp.outputs['Vector'], nb.inputs['Vector'])
    r1 = ramp(nt, [(0.28, '#5DBFCB'), (0.48, '#B5EEF1'), (0.68, '#F6FEFF')])
    nt.links.new(nb.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(r1.outputs['Color'], b.inputs['Emission Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.55
    bump.inputs['Distance'].default_value = 0.12
    nt.links.new(nb.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    M['waterfall'] = m

    # --- foliage ------------------------------------------------------------
    def foliage(name, c0, c1, c2, rough=0.7, sheen=0.2):
        m, nt, b = _new_mat(name)
        tc = nt.nodes.new('ShaderNodeTexCoord')
        n1 = nt.nodes.new('ShaderNodeTexNoise')
        n1.inputs['Scale'].default_value = 2.8
        n1.inputs['Detail'].default_value = 4.0
        n1.inputs['Roughness'].default_value = 0.6
        nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
        r1 = ramp(nt, [(0.28, c0), (0.52, c1), (0.78, c2)])
        nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
        nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
        nb = nt.nodes.new('ShaderNodeTexNoise')
        nb.inputs['Scale'].default_value = 9.0
        nb.inputs['Detail'].default_value = 5.0
        nt.links.new(tc.outputs['Object'], nb.inputs['Vector'])
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.45
        bump.inputs['Distance'].default_value = 0.12
        nt.links.new(nb.outputs['Fac'], bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
        b.inputs['Roughness'].default_value = rough
        b.inputs['Sheen Weight'].default_value = sheen
        b.inputs['Specular IOR Level'].default_value = 0.3
        return m

    M['leaf_deep'] = foliage('Leaf_Deep', '#153B2F', '#24573D', '#3B744B')
    M['leaf_mid'] = foliage('Leaf_Mid', '#24543A', '#3F7A48', '#6B9C55')
    M['leaf_sun'] = foliage('Leaf_Sun', '#456D34', '#6E9647', '#A6B65A')
    M['leaf_olive'] = foliage('Leaf_Olive', '#3D5732', '#66813E', '#9BA251')
    M['leaf_blossom'] = foliage('Leaf_Blossom', '#C97686', '#EEA7AD', '#FAD3CF', rough=0.75, sheen=0.3)
    M['leaf_pine'] = foliage('Leaf_Pine', '#163C34', '#28574A', '#417A5E')
    M['leaf_bush'] = foliage('Leaf_Bush', '#2C5635', '#4A7A43', '#7F9F55')

    # --- bark ---------------------------------------------------------------
    m, nt, b = _new_mat('Bark')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 4.5
    n1.inputs['Detail'].default_value = 6.0
    n1.inputs['Distortion'].default_value = 0.8
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r1 = ramp(nt, [(0.25, '#2B201B'), (0.5, '#4A3728'), (0.75, '#75583F')])
    nt.links.new(n1.outputs['Fac'], r1.inputs['Fac'])
    nt.links.new(r1.outputs['Color'], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.55
    bump.inputs['Distance'].default_value = 0.08
    nt.links.new(n1.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.88
    M['bark'] = m

    # --- clouds -------------------------------------------------------------
    m, nt, b = _new_mat('Cloud')
    b.inputs['Base Color'].default_value = rgba('#F3EDE6')
    b.inputs['Roughness'].default_value = 1.0
    b.inputs['Sheen Weight'].default_value = 0.35
    b.inputs['Emission Color'].default_value = rgba('#FFE7D6')
    b.inputs['Emission Strength'].default_value = 0.06
    b.inputs['Specular IOR Level'].default_value = 0.15
    M['cloud'] = m
    M['cloud_soft'] = simple_mat('Cloud_Soft', '#F6EFE8', rough=1.0, emission='#FFE7D6', emit_strength=0.08)

    # --- misc ----------------------------------------------------------------
    M['bird'] = simple_mat('Bird_Silhouette', '#162426', rough=0.8)
    M['star'] = simple_mat('Star', '#EAF2FF', rough=0.3, emission='#EAF2FF', emit_strength=12.0)
    M['firefly'] = simple_mat('Firefly', '#FFF2B0', rough=0.3, emission='#FFE07A', emit_strength=20.0)

    m, nt, b = _new_mat('Moon')
    b.inputs['Base Color'].default_value = rgba('#DCE8F2')
    b.inputs['Roughness'].default_value = 0.9
    b.inputs['Emission Color'].default_value = rgba('#CFE0F4')
    b.inputs['Emission Strength'].default_value = 2.2
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 2.2
    n1.inputs['Detail'].default_value = 5.0
    n1.inputs['Roughness'].default_value = 0.6
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    cr = ramp(nt, [(0.34, '#9FB3C9'), (0.52, '#D6E2EF'), (0.72, '#F4F7FA')])
    nt.links.new(n1.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], b.inputs['Emission Color'])
    M['moon'] = m

    M['flower_white'] = simple_mat('Flower_White', '#F6F1E2', rough=0.7, emission='#F6F1E2', emit_strength=0.05)
    M['flower_pink'] = simple_mat('Flower_Pink', '#F2A7B5', rough=0.7)
    M['flower_yellow'] = simple_mat('Flower_Yellow', '#F2CE62', rough=0.7)
    return M


# ---------------------------------------------------------------------------
# Camera helpers
# ---------------------------------------------------------------------------

def screen_ray(cam_obj, u, v, dist=100.0):
    """World point at normalised screen coords (u from left, v from bottom) and distance along view."""
    cam = cam_obj.data
    q = cam_obj.matrix_world.to_quaternion()
    aspect = (cam_obj.get('aspect_w', 16.0)) / (cam_obj.get('aspect_h', 9.0))
    if cam.sensor_fit == 'VERTICAL' or (cam.sensor_fit == 'AUTO' and aspect < 1.0):
        h = 2 * math.tan(cam.angle / 2) if cam.type == 'PERSP' and cam.sensor_fit != 'AUTO' else None
    # derive directly from camera frame using sensor fit rules
    lens = cam.lens
    sw = cam.sensor_width
    sh = cam.sensor_height
    # Blender AUTO: sensor width maps to the larger image dimension
    if cam.sensor_fit == 'AUTO':
        if aspect >= 1.0:
            half_w = (sw / 2) / lens
            half_h = half_w / aspect
        else:
            half_h = (sw / 2) / lens
            half_w = half_h * aspect
    elif cam.sensor_fit == 'HORIZONTAL':
        half_w = (sw / 2) / lens
        half_h = half_w / aspect
    else:
        half_h = (sh / 2) / lens
        half_w = half_h * aspect
    x = (u * 2 - 1) * half_w
    y = (v * 2 - 1) * half_h
    local = Vector((x, y, -1.0))
    return cam_obj.matrix_world.translation + q @ local.normalized() * dist


def make_camera(name, loc, target, lens=55.0, aspect=(16, 9), coll=None, shift_x=0.0, shift_y=0.0):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.sensor_width = 36.0
    cam.sensor_fit = 'AUTO'
    cam.clip_end = 500.0
    cam.shift_x = shift_x
    cam.shift_y = shift_y
    ob = bpy.data.objects.new(name, cam)
    ob['aspect_w'] = float(aspect[0])
    ob['aspect_h'] = float(aspect[1])
    coll.objects.link(ob) if coll else bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    return ob

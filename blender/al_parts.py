"""Aerolith — reusable natural and architectural pieces."""
import bpy
import bmesh
import math
import random
from math import sin, cos, pi, radians, sqrt, atan2, exp
from mathutils import Vector, Matrix, Euler
from al_common import (
    fbm, obj_from_bm, add_bevel, mesh_from_faces, bm_ico, bm_cone, add_cyl, add_sphere,
    add_uvsphere, add_box, add_rod, add_torus, add_curve_tube, add_empty, edge_xy, edge_factor,
    top_height, base_height, inside, polar_u, gauss, clamp, lerp, smoothstep, river_at, TH_LIP,
    ground, screen_ray,
)


# ---------------------------------------------------------------------------
# Generic organic helpers
# ---------------------------------------------------------------------------

def tube_bm(points, radii, sides=8, cap=True, jitter=0.0, seed=0.0):
    """Build a tube along a polyline of Vector points."""
    bm = bmesh.new()
    rings = []
    n = len(points)
    for i, (p, r) in enumerate(zip(points, radii)):
        p = Vector(p)
        if i == 0:
            tan = (Vector(points[1]) - p)
        elif i == n - 1:
            tan = (p - Vector(points[i - 1]))
        else:
            tan = (Vector(points[i + 1]) - Vector(points[i - 1]))
        tan.normalize()
        ref = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
        b1 = tan.cross(ref).normalized()
        b2 = tan.cross(b1).normalized()
        ring = []
        for j in range(sides):
            a = 2 * pi * j / sides
            rr = r * (1.0 + jitter * fbm(cos(a) + seed, sin(a) - seed, i * 0.8 + seed, 2, seed))
            ring.append(bm.verts.new(p + (b1 * cos(a) + b2 * sin(a)) * rr))
        rings.append(ring)
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bm.normal_update()
    return bm


def tube_object(name, points, radii, mat, coll, parent=None, sides=8, smooth=True, cap=True, jitter=0.04, seed=0.0):
    bm = tube_bm(points, radii, sides=sides, cap=cap, jitter=jitter, seed=seed)
    return obj_from_bm(name, bm, mat, coll, parent=parent, smooth=smooth, sharp_angle=70 if smooth else None)


def blob_bm(seed, subdiv=2, rough=0.3, squash=0.94, offset=(0, 0, 0), radius=1.0):
    bm = bm_ico(radius, subdiv)
    for v in bm.verts:
        p = v.co.normalized()
        n1 = fbm(p.x * 2.0 + seed * 2.3, p.y * 2.0 - seed * 1.7, p.z * 2.0 + seed * 0.9, 4, seed * 0.31)
        n2 = fbm(p.x * 4.6 - seed, p.y * 4.6 + seed, p.z * 4.6, 3, seed * 0.77)
        s = 1.0 + rough * (n1 * 2.6) + rough * 0.42 * (n2 * 2.4)
        s += 0.045 * sin(p.x * 9.0 + seed) * sin(p.y * 8.0 + seed * 1.7) * sin(p.z * 8.0)
        v.co = Vector((p.x * s * radius + offset[0], p.y * s * radius + offset[1], p.z * s * radius * squash + offset[2]))
    return bm


def add_blob(name, loc, scale, mat, coll, parent=None, seed=0.0, subdiv=2, rough=0.3, rot_z=0.0, squash=0.94):
    bm = blob_bm(seed, subdiv=subdiv, rough=rough, squash=squash)
    return obj_from_bm(name, bm, mat, coll, parent=parent, loc=loc, rot=(0, 0, rot_z), scale=scale, smooth=True)


def make_disc_mesh(name, radius, mat, coll, loc, scale=(1, 1, 1), sides=18, subdiv=2, rough=0.18, seed=0.0,
                   parent=None):
    """Flat-ish rock slab from a displaced icosphere."""
    bm = bm_ico(1.0, subdiv)
    for v in bm.verts:
        p = v.co.normalized()
        n = fbm(p.x * 2.2 + seed, p.y * 2.2 - seed, p.z * 2.2 + seed * 0.5, 3, seed * 0.4)
        s = 1.0 + rough * n * 2.8
        v.co = Vector((p.x * s, p.y * s, p.z * 0.22 * s))
    return obj_from_bm(name, bm, mat, coll, parent=parent, loc=loc, rot=(0, 0, seed), scale=(radius * scale[0], radius * scale[1], radius * scale[2]), smooth=True)


# ---------------------------------------------------------------------------
# Trees, pines, bushes
# ---------------------------------------------------------------------------

def make_tree(name, base, height, radius, seed, mats, coll, style='round', trunk_radius=None,
              lean=(0.0, 0.0), fruit_mat=None, lanterns=False, subdiv=2, blobs=6, parent=None,
              tufts=5, trunk_mat=None, wind=0.0):
    """A sculpted broadleaf tree. base is world/local (if parent, pass local). mats are foliage only."""
    rng = random.Random(seed * 97 + 13)
    base = Vector(base)
    bmats = [m for m in mats if m is not None]
    trunk_mat = trunk_mat or MAT_BARK
    tr = trunk_radius if trunk_radius is not None else max(0.085, 0.055 * height)
    # trunk centerline
    z_top = height * (0.74 if style == 'round' else 0.82)
    pts = [
        Vector((0, 0, -0.15)),
        Vector((0.08 * tr * 3 + lean[0] * 0.12 + wind * 0.2, 0.05 * tr * 3 + lean[1] * 0.12, height * 0.24)),
        Vector((-0.12 * tr * 2 + lean[0] * 0.5 + wind * 0.5, 0.08 * tr * 2 + lean[1] * 0.5, height * 0.48)),
        Vector((lean[0] * 0.86 + wind * 0.8, lean[1] * 0.86, z_top * 0.82)),
        Vector((lean[0] + wind, lean[1], z_top)),
    ]
    radii = [tr * 1.25, tr, tr * 0.82, tr * 0.62, tr * 0.42]
    tube_object(name + '_Trunk', pts, radii, trunk_mat, coll, parent=parent, sides=9, jitter=0.07, seed=seed)
    # root flares
    if height > 2.2:
        for k in range(3):
            a = rng.uniform(0, 2 * pi)
            p1 = Vector((cos(a) * tr * 0.6, sin(a) * tr * 0.6, 0.18))
            p2 = Vector((cos(a) * tr * 2.2, sin(a) * tr * 2.2, -0.05))
            add_rod(name + f'_Root{k}', p1, p2, tr * 0.35, trunk_mat, coll, parent=parent, r2=tr * 0.16)

    cx, cy, cz = lean[0] + wind, lean[1], z_top + height * 0.07
    if style == 'round':
        subdiv = max(subdiv, 3)
    # main canopy cluster
    blob_specs = []
    if style == 'tall':
        blob_specs.append((0.0, 0.0, 0.12, 0.62, 0.60, 0.95))
        for i in range(blobs - 1):
            a = i * 2.399 + seed
            zz = 0.55 * sin(i * 1.7 + seed) - 0.2
            blob_specs.append((cos(a) * 0.30, sin(a) * 0.30, zz, 0.46, 0.44, 0.64))
    else:
        blob_specs.append((0.02, -0.02, 0.16, 0.92, 0.86, 0.71))
        for i in range(blobs - 1):
            a = i * 2.399 + seed * 0.7
            ring = 0.57 + 0.10 * sin(i * 1.3 + seed)
            zz = 0.16 * sin(i * 1.9 + seed * 0.8) - 0.06
            sc = 0.58 + 0.10 * sin(i * 2.2 + seed)
            blob_specs.append((cos(a) * ring, sin(a) * ring, zz, sc, sc * 0.92, sc * 0.74))
    for i, (ox, oy, oz, sx, sy, sz) in enumerate(blob_specs):
        mat = bmats[i % len(bmats)]
        add_blob(f'{name}_Canopy{i}', (cx + ox * radius, cy + oy * radius, cz + oz * radius),
                 (sx * radius, sy * radius, sz * radius), mat, coll, parent=parent,
                 seed=seed * 1.13 + i * 0.71, subdiv=subdiv, rough=0.28, rot_z=rng.uniform(0, 6.28))
    # little leaf tufts to break the silhouette
    if tufts:
        for i in range(tufts):
            a = i * 2.399 + seed * 1.9 + rng.uniform(-0.3, 0.3)
            rr = radius * rng.uniform(0.72, 0.98)
            zz = cz + radius * rng.uniform(-0.28, 0.5)
            add_blob(f'{name}_Tuft{i}', (cx + cos(a) * rr, cy + sin(a) * rr * 0.9, zz),
                     (radius * 0.30, radius * 0.28, radius * 0.23), bmats[(i + 1) % len(bmats)],
                     coll, parent=parent, seed=seed * 0.7 + i * 1.31, subdiv=1, rough=0.34)
    # fruit
    if fruit_mat is not None:
        bm = bmesh.new()
        nf = rng.randint(12, 19)
        for j in range(nf):
            a = rng.uniform(0, 2 * pi)
            elev = rng.uniform(-0.25, 0.75)
            rr = radius * rng.uniform(0.78, 1.0)
            px = cx + cos(a) * cos(elev) * rr
            py = cy + sin(a) * cos(elev) * rr * 0.9
            pz = cz + 0.05 * radius + sin(elev) * radius * 0.62
            m = Matrix.Translation(Vector((px, py, pz))) @ Matrix.Scale(rng.uniform(0.075, 0.105), 4)
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m)
        obj_from_bm(name + '_Fruit', bm, fruit_mat, coll, parent=parent, smooth=True)
    # hanging lanterns
    lantern_pts = []
    if lanterns:
        nl = 11
        for j in range(nl):
            a = j * 2.399 + seed * 0.5 + 0.3
            rr = radius * rng.uniform(0.58, 0.98)
            lx, ly = cx + cos(a) * rr, cy + sin(a) * rr * 0.86
            lz = cz - radius * rng.uniform(0.56, 0.88)
            top = Vector((cx + cos(a) * rr * 0.45, cy + sin(a) * rr * 0.4, cz - radius * 0.06))
            bottom = Vector((lx, ly, lz))
            rnd = random.Random(int(seed * 31 + j * 7))
            string_len = rnd.uniform(0.55, 1.0)
            s_top = bottom + (top - bottom) * string_len
            add_rod(f'{name}_LanternString{j}', s_top, bottom, 0.011, MAT_IRON, coll, parent=parent, seg=6)
            add_sphere(f'{name}_Lantern{j}', 0.125 + 0.02 * (j % 3), bottom - Vector((0, 0, 0.14)), MAT_LANTERN, coll, parent=parent,
                       subdiv=2, scale=(1, 1, 1.15))
            # little brass cap
            add_cyl(f'{name}_LanternCap{j}', 0.065, 0.022, 0.09, bottom - Vector((0, 0, 0.30)), MAT_BRASS, coll,
                    parent=parent, seg=10)
            lantern_pts.append(bottom + Vector((0, 0, 0.14)))
    return lantern_pts


# Globals filled by init_globals so tree helper can access metals/lantern material.
MAT_IRON = None
MAT_BRASS = None
MAT_LANTERN = None
MAT_SPARK = None
MAT_BARK = None


def init_globals(M):
    global MAT_IRON, MAT_BRASS, MAT_LANTERN, MAT_SPARK, MAT_BARK
    MAT_IRON = M['iron']
    MAT_BRASS = M['brass']
    MAT_LANTERN = M['lantern']
    MAT_SPARK = M['spark']
    MAT_BARK = M['bark']


def make_pine(name, base, height, radius, seed, mat, coll, trunk_mat, parent=None, tiers=6):
    rng = random.Random(seed * 31 + 7)
    base = Vector(base)
    tube_object(name + '_Trunk', [base + Vector((0, 0, -0.1)), base + Vector((0.02, 0, height * 0.45)),
                                   base + Vector((0, 0, height * 0.85))],
                [radius * 0.16, radius * 0.11, radius * 0.04], trunk_mat, coll, parent=parent, sides=7)
    for i in range(tiers):
        t = i / (tiers - 1)
        zc = height * (0.20 + 0.68 * t)
        r = radius * (1.0 - 0.82 * t) * rng.uniform(0.92, 1.06)
        h = height * (0.27 - 0.10 * t)
        seg = 16
        verts = [Vector((0, 0, h * 0.68))]
        for j in range(seg):
            a = 2 * pi * j / seg
            rr = r * (1.0 + 0.18 * (1 if j % 2 == 0 else -1) * rng.uniform(0.4, 1.0))
            zz = -h * 0.32 - (0.08 * h if j % 2 else 0.0)
            verts.append(Vector((cos(a) * rr, sin(a) * rr, zz)))
        # underside center slightly raised
        verts.append(Vector((0, 0, -h * 0.18)))
        faces = []
        for j in range(seg):
            faces.append((0, 1 + j, 1 + (j + 1) % seg))
            faces.append((seg + 1, 1 + (j + 1) % seg, 1 + j))
        bm = bmesh.new()
        vv = [bm.verts.new(v) for v in verts]
        for f in faces:
            bm.faces.new([vv[k] for k in f])
        bm.normal_update()
        obj_from_bm(f'{name}_Tier{i}', bm, mat, coll, parent=parent, loc=base + Vector((0, 0, zc)),
                    rot=(0, 0, rng.uniform(0, 6.28)), smooth=True, sharp_angle=35)


def make_bush(name, loc, radius, seed, mats, coll, parent=None):
    rng = random.Random(seed * 13 + 5)
    loc = Vector(loc)
    for i in range(rng.randint(2, 4)):
        a = rng.uniform(0, 2 * pi)
        rr = radius * rng.uniform(0.0, 0.55) if i else 0.0
        add_blob(f'{name}_{i}', loc + Vector((cos(a) * rr, sin(a) * rr, radius * 0.5)),
                 (radius * rng.uniform(0.7, 1.0), radius * rng.uniform(0.65, 0.92), radius * rng.uniform(0.5, 0.75)),
                 mats[i % len(mats)], coll, parent=parent, seed=seed + i * 0.83, subdiv=2, rough=0.32)


def make_flower(pos, mat, coll, seed, scale=1.0, parent=None):
    """Small five-petal flower; petals as flattened spheres in one mesh."""
    rng = random.Random(seed * 19 + 3)
    bm = bmesh.new()
    # petals around origin, facing up
    for k in range(5):
        a = k * 2 * pi / 5 + rng.uniform(-0.1, 0.1)
        m = Matrix.Translation(Vector((cos(a) * 0.055, sin(a) * 0.055, 0.01))) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Diagonal((0.07, 0.042, 0.018, 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m)
    m = Matrix.Translation(Vector((0, 0, 0.03))) @ Matrix.Diagonal((0.035, 0.035, 0.03, 1.0))
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m)
    ob = obj_from_bm('Flower', bm, mat, coll, parent=parent, loc=pos, smooth=True, scale=(scale, scale, scale))
    return ob

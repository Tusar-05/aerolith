"""Aerolith — build the floating island scene from scratch.

Run:
    blender -b --factory-startup -P blender/al_build.py
Saves blender/aerolith.blend and blender/scene_meta.json.
"""
import os
import sys
import json
import math
import random
from math import sin, cos, pi, radians, sqrt, atan2, exp
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy
import bmesh
from al_common import (
    fbm, get_coll, add_empty, obj_from_bm, add_bevel, mesh_from_faces, bm_ico, bm_cone, add_cyl, add_sphere,
    add_uvsphere, add_box, add_rod, add_torus, add_curve_tube, make_camera, screen_ray, simple_mat,
    build_materials, rgb, rgba, edge_xy, edge_factor, top_height, base_height, ground, inside, polar_u,
    river_at, river_width, RIVER_CTRL, OUTLET, TH_LIP, HOUSE_XY, HOUSE_Z, WELL_XY, WELL_Z, STAIR_TOP_XY,
    STAIR_TOP_Z, POND_XY, FOOTPATH, path_point, dist_to_polyline, BODY_PROFILE, body_scale_at_depth,
    gauss, clamp, lerp, smoothstep, fbm as _fbm, RX, RY,
)
import al_parts as P
import al_landmarks as L
import al_moods
from al_moods import apply_mood, setup_cycles, MOODS

ROOT_DIR = os.path.dirname(HERE)
BLEND_PATH = os.path.join(HERE, 'aerolith.blend')
META_PATH = os.path.join(HERE, 'scene_meta.json')


# ===========================================================================
# Island mesh
# ===========================================================================

def build_island_mesh(M, coll):
    SEG, NR = 144, 42
    verts, faces, mids = [], [], []
    verts.append((0.0, 0.0, top_height(0, 0)))
    rings = []
    for i in range(1, NR + 1):
        u = i / NR
        ring = []
        for j in range(SEG):
            th = 2 * pi * j / SEG
            x, y = edge_xy(th, u)
            ring.append(len(verts))
            verts.append((x, y, top_height(x, y)))
        rings.append(ring)
    for j in range(SEG):
        faces.append((0, rings[0][j], rings[0][(j + 1) % SEG]))
        mids.append(0)
    for i in range(NR - 1):
        a, b = rings[i], rings[i + 1]
        for j in range(SEG):
            faces.append((a[j], b[j], b[(j + 1) % SEG], a[(j + 1) % SEG]))
            mids.append(0)
    # underside
    prev = rings[-1]
    z_rim_sum = 0.0
    for k, (s, depth) in enumerate(BODY_PROFILE):
        ring = []
        for j in range(SEG):
            th = 2 * pi * j / SEG
            rimz = top_height(*edge_xy(th, 0.995))
            z_rim_sum += rimz
            n1 = fbm(cos(th) * 2.4 + k * 0.13, sin(th) * 2.4 - k * 0.07, depth * 0.45, 4, 11.0 + k * 0.31)
            n2 = fbm(cos(th) * 5.2 + k * 0.21, sin(th) * 5.2, depth * 1.1, 3, 5.0 + k * 0.17)
            rmul = 1.0 + (0.050 + 0.021 * k) * n1 * 2.6
            rmul += min(0.085, 0.018 + 0.006 * k) * sin(th * 6.0 + k * 0.62 + 0.8 * n1 * 4.0)
            if k == 0:
                rmul = 1.032
            x, y = edge_xy(th, s * rmul)
            jz = (0.12 + 0.05 * k) * n2 * 2.2 * min(1.0, k / 2.0)
            z = rimz - depth * (1.0 + 0.035 * n1 * 2.0) - jz
            ring.append(len(verts))
            verts.append((x, y, z))
        for j in range(SEG):
            faces.append((prev[j], ring[j], ring[(j + 1) % SEG], prev[(j + 1) % SEG]))
            mids.append(1 if k == 0 else 2)
        prev = ring
    mean_rim = z_rim_sum / (SEG * len(BODY_PROFILE))
    tip = len(verts)
    verts.append((0.75, -0.35, mean_rim - 9.15))
    for j in range(SEG):
        faces.append((prev[j], tip, prev[(j + 1) % SEG]))
        mids.append(2)
    ob = mesh_from_faces('Island', verts, faces, None, coll, smooth=True, materials=[M['grass'], M['soil'], M['rock']],
                         material_indices=mids, sharp_angle=78)
    return ob


def add_hanging_rock(name, loc, scale, seed, M, coll):
    bm = bm_ico(1.0, 3)
    for v in bm.verts:
        p = v.co.normalized()
        n1 = fbm(p.x * 1.7 + seed, p.y * 1.7 - seed, p.z * 1.7 + seed * 0.4, 4, seed * 0.21)
        n2 = fbm(p.x * 4.1, p.y * 4.1 + seed, p.z * 4.1, 3, seed * 0.43)
        s = 1.0 + 0.38 * n1 * 2.5 + 0.15 * n2 * 2.2
        if p.z < 0:
            taper = 1.0 - 0.72 * (-p.z) ** 1.25
            zz = p.z * 2.25
        else:
            taper = 1.0
            zz = p.z * 0.8
        v.co = Vector((p.x * s * taper, p.y * s * taper * 0.92, zz * s))
    ob = obj_from_bm(name, bm, M['rock'], coll, loc=loc, scale=scale, smooth=True, sharp_angle=78)
    return ob


def build_underside_details(M, coll):
    # secondary hanging crags
    for i, (loc, scale, seed) in enumerate([
        ((1.35, -1.7, -5.35), (1.55, 1.35, 1.65), 2.1),
        ((-2.55, -0.9, -4.95), (1.25, 1.10, 1.35), 4.4),
        ((0.1, 2.25, -5.1), (1.35, 1.15, 1.5), 6.3),
        ((3.25, 0.45, -5.75), (1.10, 1.0, 1.25), 8.8),
    ]):
        add_hanging_rock(f'Island_Crag{i}', loc, scale, seed, M, coll)

    # ---- roots and vines -----------------------------------------------------
    rng = random.Random(5150)
    n_vines = 22
    for i in range(n_vines):
        th = -2.75 + i * 0.135 + rng.uniform(-0.04, 0.04)
        thick = i in (2, 6, 11, 15)
        rad = rng.uniform(0.085, 0.12) if thick else rng.uniform(0.032, 0.058)
        z_rim = top_height(*edge_xy(th, 0.996))
        r = rng.uniform(1.7, 3.4) if not thick else rng.uniform(2.6, 4.2)
        wob = rng.uniform(-0.12, 0.12)
        pts = [
            edge_xy(th, 1.015) + (0,),
        ]
        pts = [Vector((edge_xy(th, 1.008)[0], edge_xy(th, 1.008)[1], z_rim - 0.22))]
        pts.append(Vector((edge_xy(th + wob * 0.5, 1.085)[0], edge_xy(th + wob * 0.5, 1.085)[1], z_rim - 0.22 - r * 0.34)))
        pts.append(Vector((edge_xy(th + wob, 1.06)[0], edge_xy(th + wob, 1.06)[1], z_rim - 0.22 - r * 0.68)))
        pts.append(Vector((edge_xy(th - wob * 0.6, 1.01)[0], edge_xy(th - wob * 0.6, 1.01)[1], z_rim - 0.22 - r)))
        mat = M['leaf_deep'] if i % 3 == 0 else M['bark']
        add_curve_tube(f'Vine{i:02d}', pts, rad, mat, coll, radii=[1.0, 0.82, 0.58, 0.22] if thick else [1.0, 0.8, 0.55, 0.15])
        # little leaves on some vines
        if i % 2 == 0:
            for k in range(rng.randint(2, 4)):
                tt = rng.uniform(0.35, 0.95)
                idx = 1 if tt < 0.5 else (2 if tt < 0.8 else 3)
                base = pts[idx].lerp(pts[min(idx + 1, 3)], (tt * 3) % 1)
                off = Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(-0.1, 0.05)))
                P.add_blob(f'VineLeaf{i}_{k}', base + off, (0.17, 0.12, 0.05), M['leaf_mid'] if k % 2 else M['leaf_deep'], coll,
                           seed=i * 0.71 + k, subdiv=1, rough=0.35, rot_z=rng.uniform(0, 6))

    # ---- glowing crystal clusters on the cliff -------------------------------
    cl_specs = [(-1.26, 2.15, 1.0), (-0.62, 3.15, 0.85), (-0.04, 2.05, 0.8), (-1.86, 3.25, 0.85), (0.55, 3.9, 0.7)]
    first_anchor = None
    for ci, (th, depth, size) in enumerate(cl_specs):
        rim = top_height(*edge_xy(th, 0.995))
        s = body_scale_at_depth(depth)
        bc = Vector((edge_xy(th, s + 0.045)[0], edge_xy(th, s + 0.045)[1], rim - depth))
        radial = Vector((cos(th), sin(th), 0.0))
        tang = Vector((-sin(th), cos(th), 0.0))
        crng = random.Random(700 + ci * 13)
        ncr = 8 if ci < 3 else 6
        for k in range(ncr):
            off = tang * crng.uniform(-0.62, 0.62) * size + radial * crng.uniform(-0.12, 0.12) + Vector((0, 0, crng.uniform(-0.48, 0.42) * size))
            base = bc + off - radial * 0.15
            dirv = (radial * crng.uniform(0.35, 0.9) + Vector((0, 0, -1.0)) + tang * crng.uniform(-0.45, 0.45)).normalized()
            length = crng.uniform(0.42, 0.92) * size
            rad = crng.uniform(0.09, 0.17) * size
            bm = bmesh.new()
            seg = 6
            rings = []
            for h, rr in [(0.0, rad * 0.78), (0.28, rad), (0.8, rad * 0.9), (1.0, rad * 0.08)]:
                ring = []
                for j in range(seg):
                    a = 2 * pi * j / seg + k * 0.4
                    w = 1.0 + 0.14 * sin(j * 2.3 + k + h * 5.0)
                    ring.append(bm.verts.new((cos(a) * rr * w, sin(a) * rr * w, h * length)))
                rings.append(ring)
            for ri in range(3):
                for j in range(seg):
                    bm.faces.new((rings[ri][j], rings[ri][(j + 1) % seg], rings[ri + 1][(j + 1) % seg], rings[ri + 1][j]))
            bm.faces.new(list(reversed(rings[0])))
            q = Vector((0, 0, 1)).rotation_difference(dirv)
            ob = obj_from_bm(f'Crystal_{ci}_{k}', bm, M['crystal'], coll, loc=base, rot=q.to_euler(), smooth=False)
        if ci == 0:
            first_anchor = bc + radial * 0.55 + Vector((0, 0, -0.15))
    # practical crystal light
    if first_anchor is not None:
        ld = bpy.data.lights.new('P_Crystal', 'POINT')
        ld.color = (0.25, 0.85, 0.95)
        ld.energy = 4.0
        ld.shadow_soft_size = 0.6
        ob = bpy.data.objects.new('P_Crystal', ld)
        ob.location = first_anchor + Vector((0, -0.3, -0.2))
        coll.objects.link(ob)
    return first_anchor


# ===========================================================================
# Ground cover, outcrops, flowers
# ===========================================================================

def _tuft_mesh():
    rng = random.Random(42)
    verts, faces = [], []
    for k in range(7):
        a = k * 2 * pi / 7 + rng.uniform(-0.3, 0.3)
        rad = rng.uniform(0.02, 0.14)
        base = Vector((cos(a) * rad, sin(a) * rad, 0))
        h = rng.uniform(0.25, 0.52)
        lean = Vector((cos(a + rng.uniform(-0.7, 0.7)), sin(a + rng.uniform(-0.7, 0.7)), 0)) * rng.uniform(0.08, 0.22)
        tang = Vector((-sin(a), cos(a), 0)) * rng.uniform(0.022, 0.038)
        lvls = []
        for tt, wfac in [(0.0, 1.0), (0.5, 0.75), (1.0, 0.0)]:
            c = base + lean * (tt * tt) + Vector((0, 0, h * tt))
            wv = tang * wfac
            lvls.append((c - wv, c + wv))
        b = len(verts)
        verts += [lvls[0][0], lvls[0][1], lvls[1][0], lvls[1][1], lvls[2][0]]
        faces += [(b, b + 1, b + 3, b + 2), (b + 2, b + 3, b + 4)]
    me = bpy.data.meshes.new('GrassTuft')
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    return me


def scatter_ground_cover(M, coll):
    rng = random.Random(2024)
    tuft_me = _tuft_mesh()
    tuft_me.materials.append(M['leaf_sun'])
    tuft_mat2 = M['leaf_bush']
    tuft_me2 = tuft_me.copy()
    tuft_me2.materials.clear()
    tuft_me2.materials.append(tuft_mat2)
    avoid = [(HOUSE_XY[0], HOUSE_XY[1], 3.15), (WELL_XY[0], WELL_XY[1], 2.9), (STAIR_TOP_XY[0], STAIR_TOP_XY[1], 1.3)]

    def clear(x, y, margin=0.0):
        for cx, cy, r in avoid:
            if (x - cx) ** 2 + (y - cy) ** 2 < (r + margin) ** 2:
                return False
        if dist_to_polyline(x, y, FOOTPATH) < 0.42 + margin:
            return False
        if sqrt((x - POND_XY[0]) ** 2 + (y - POND_XY[1]) ** 2) < 1.45 + margin:
            return False
        # river
        d, t = nearest_river_simple(x, y)
        if d < river_width(t) * 0.65 + 0.25 + margin:
            return False
        return True

    n_tufts = 0
    attempts = 0
    while n_tufts < 280 and attempts < 2500:
        attempts += 1
        th = rng.uniform(0, 2 * pi)
        u = sqrt(rng.uniform(0.12, 0.93))
        x, y = edge_xy(th, u)
        if not clear(x, y):
            continue
        z = top_height(x, y) - 0.02
        me = tuft_me if rng.random() < 0.62 else tuft_me2
        ob = bpy.data.objects.new(f'Tuft{n_tufts:03d}', me)
        ob.location = (x, y, z)
        ob.rotation_euler = (0, 0, rng.uniform(0, 6.28))
        s = rng.uniform(0.75, 1.35)
        ob.scale = (s, s, s * rng.uniform(0.8, 1.25))
        coll.objects.link(ob)
        n_tufts += 1

    # flowers
    fcols = [M['flower_white'], M['flower_pink'], M['flower_yellow']]
    n_fl = 0
    attempts = 0
    while n_fl < 86 and attempts < 1200:
        attempts += 1
        th = rng.uniform(0, 2 * pi)
        u = sqrt(rng.uniform(0.14, 0.91))
        x, y = edge_xy(th, u)
        if not clear(x, y, -0.05):
            continue
        # cluster flowers near each other
        for k in range(rng.randint(1, 3)):
            dx, dy = rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22)
            xx, yy = x + dx, y + dy
            if not inside(xx, yy, 0.94):
                continue
            P.make_flower((xx, yy, top_height(xx, yy) + 0.08), fcols[(n_fl + k) % 3], coll, seed=n_fl + k + 10.0,
                          scale=rng.uniform(1.1, 1.6))
            n_fl += 1

    # boulders / outcrops
    rock_spots = [(-5.6, -1.6, 0.85, 0.72, 0.62), (2.2, 3.85, 0.8, 0.65, 0.55), (5.6, -3.05, 0.72, 0.62, 0.5),
                  (-0.95, -3.9, 0.62, 0.5, 0.42), (0.35, 0.9, 0.52, 0.46, 0.4), (3.3, 4.35, 0.95, 0.72, 0.66),
                  (-2.35, 3.55, 0.75, 0.6, 0.55), (2.55, -2.85, 0.48, 0.42, 0.36), (-4.65, 2.35, 0.6, 0.5, 0.46),
                  (6.35, 2.0, 0.6, 0.52, 0.45), (-6.6, -0.7, 0.9, 0.7, 0.72), (1.1, 4.95, 0.68, 0.58, 0.5)]
    for i, (x, y, sx, sy, sz) in enumerate(rock_spots):
        if not inside(x, y, 0.94):
            continue
        P.add_blob(f'Boulder{i}', (x, y, top_height(x, y) + sz * 0.25), (sx, sy, sz), M['rock'], coll,
                   seed=800.0 + i * 2.1, subdiv=2, rough=0.36, rot_z=i * 1.3)
    return n_tufts, n_fl


def nearest_river_simple(x, y):
    # approximate using RIVER_CTRL's smooth path computed in al_common
    from al_common import nearest_river
    return nearest_river(x, y)


# ===========================================================================
# Clouds, birds, stars, fireflies, sky props
# ===========================================================================

def make_cloud(name, loc, base_r, span, n_puffs, seed, mat, coll, subdiv=3, height=0.74, bottom=-0.34):
    """Soft cumulus made from many overlapping displaced blobs with a flat-ish underside."""
    rng = random.Random(int(seed * 1000) + 7)
    bm = bmesh.new()
    n = max(n_puffs, 9)
    for k in range(n):
        # distribute along an elliptical footprint, denser in the middle
        t = rng.triangular(-1.0, 0.0, 1.0) if k else 0.0
        cx = t * span * base_r
        edge = abs(t)
        rr = base_r * rng.uniform(0.52, 0.80) * (1.0 - 0.42 * edge * edge)
        if k == 0:
            rr = base_r * 0.86
        # top puffs sit toward the middle and crown the cloud
        crown = rng.random() < 0.42 and edge < 0.72
        if crown:
            rr *= 0.72
            cz = rr * rng.uniform(0.95, 1.35) + base_r * 0.20
            cx *= 0.78
        else:
            cz = rr * rng.uniform(0.10, 0.42)
        cy = rng.uniform(-0.55, 0.55) * base_r * 0.62
        tbm = bm_ico(1.0, subdiv)
        tbm.verts.index_update()
        vs = []
        for v in tbm.verts:
            p = v.co.normalized()
            n1 = fbm(p.x * 1.7 + seed + k * 0.37, p.y * 1.7 - seed + k * 0.11, p.z * 1.7, 3, seed * 0.3 + k * 0.07)
            n2 = fbm(p.x * 4.0 - seed + k, p.y * 4.0 + seed, p.z * 4.0, 2, seed * 0.7)
            s = 1.0 + 0.10 * n1 * 2.2 + 0.035 * n2 * 2.0
            px, py, pz = p.x * s * rr + cx, p.y * s * rr * 0.88 + cy, p.z * s * rr * height
            if pz < bottom * base_r:
                pz = bottom * base_r + (pz - bottom * base_r) * 0.06
            vs.append(bm.verts.new((px, py, pz + cz)))
        for f in tbm.faces:
            bm.faces.new([vs[v.index] for v in f.verts])
        tbm.free()
    bm.normal_update()
    rot_z = rng.uniform(-0.3, 0.3)
    return obj_from_bm(name, bm, mat, coll, loc=loc, rot=(0, radians(rng.uniform(-4, 4)), rot_z), smooth=True)


def build_clouds(M, coll):
    # ---- sea of clouds below the island ----------------------------------------
    sea = []
    rng = random.Random(4242)
    rows = [(-10.0, 4.6, -8.9), (-15.0, 4.9, -9.6), (-20.5, 5.3, -10.0), (-27.0, 5.8, -10.3), (-34.0, 6.4, -10.6)]
    for ri, (y, br, z) in enumerate(rows):
        n = 8 if ri < 3 else 7
        for k in range(n):
            x = -24 + k * (48.0 / (n - 1)) + rng.uniform(-1.6, 1.6) + (3.0 if ri % 2 else 0.0)
            # leave the front-centre-left open for the waterfall's fall into mist
            if ri <= 1 and -10.5 < x < -2.5:
                xx = x + (5.5 if x < -6.5 else -4.5)
            else:
                xx = x
            zz = z + rng.uniform(-0.35, 0.45) + 0.25 * cos(k * 1.7)
            rr = br * rng.uniform(0.86, 1.14)
            sea.append(((xx, y + rng.uniform(-1.2, 1.2), zz), rr, 1.45, 15, 10.0 + ri * 3.1 + k * 0.73))
    sea += [((14.5, -9.0, -7.4), 2.3, 1.25, 12, 51.1), ((-16.2, -8.0, -7.2), 2.2, 1.2, 12, 51.7),
            ((21.5, -12.5, -8.2), 2.9, 1.3, 13, 52.3), ((-22.5, -12.0, -8.4), 2.8, 1.3, 13, 52.9),
            ((7.5, -11.5, -8.2), 2.1, 1.25, 11, 53.5), ((-12.5, -11.0, -8.6), 2.2, 1.25, 11, 54.1)]
    for i, (loc, r, span, n, seed) in enumerate(sea):
        make_cloud(f'Cloud_Sea_{i:02d}', loc, r, span, n, seed, M['cloud'], coll, subdiv=3 if r > 3.0 else 2)

    # ---- distant bank along the horizon --------------------------------------
    back = [(-52, 52, -6.5, 6.4), (-37, 58, -5.2, 6.8), (-23, 55, -7.0, 7.2), (-9, 60, -6.2, 6.6), (5, 57, -7.2, 7.4),
            (19, 62, -5.8, 6.8), (33, 56, -6.8, 7.0), (48, 53, -5.2, 6.6), (-64, 44, -5.5, 6.0), (62, 43, -5.8, 6.2),
            (-30, 72, -3.8, 7.6), (0, 76, -4.4, 8.0), (28, 73, -3.6, 7.4), (54, 66, -4.2, 7.0), (-56, 64, -4.0, 7.2)]
    for i, (x, y, z, r) in enumerate(back):
        make_cloud(f'Cloud_Bank_{i:02d}', (x, y, z), r, 1.55, 15, 3.5 + i * 0.31, M['cloud'], coll, subdiv=2, height=0.7)

    # ---- small high wisps drifting in the sky --------------------------------
    wisps = [((-24.0, 24.0, 12.0), 1.5, 1.5, 10, 9.1), ((26.0, 30.0, 16.0), 1.3, 1.5, 10, 9.2),
             ((4.0, 34.0, 21.0), 1.1, 1.5, 9, 9.3)]
    for i, (loc, r, span, n, seed) in enumerate(wisps):
        make_cloud(f'Cloud_Wisp_{i:02d}', loc, r, span, n, seed, M['cloud'], coll, subdiv=2, height=0.42, bottom=-0.18)


def build_birds(M, cam, coll):
    rng = random.Random(612)
    # loose flock placed in sky by screen coordinates on the desktop camera
    coords = [(0.56, 0.735), (0.60, 0.775), (0.645, 0.73), (0.535, 0.68), (0.685, 0.79), (0.585, 0.655),
              (0.72, 0.705), (0.62, 0.845), (0.745, 0.855), (0.78, 0.80)]
    for i, (u, v) in enumerate(coords):
        p = screen_ray(cam, u, v, 24 + (i % 4) * 2.0)
        bm = bmesh.new()
        for sgn in (-1, 1):
            m = (Matrix.Translation(Vector((sgn * 0.24, 0.02, 0))) @ Matrix.Rotation(sgn * radians(24), 4, 'Y')
                 @ Matrix.Diagonal((0.34, 0.075, 0.022, 1.0)))
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m)
        # tiny body
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0,
                                   matrix=Matrix.Diagonal((0.13, 0.055, 0.035, 1.0)))
        ob = obj_from_bm(f'Bird{i:02d}', bm, M['bird'], coll, loc=p, rot=(rng.uniform(-0.2, 0.2), rng.uniform(-0.25, 0.25), rng.uniform(-0.5, 0.5)),
                         scale=(1.05, 1.05, 1.05), smooth=True)


def build_stars(M, cam, coll):
    rng = random.Random(7781)
    bm = bmesh.new()
    n = 1050
    for i in range(n):
        # some clustering along a tilted milky band
        if i % 5 < 2:
            a = rng.uniform(0, 2 * pi)
            band = rng.gauss(0, 0.14)
            d = Vector((cos(a) * cos(band), sin(a) * cos(band), sin(band)))
            # tilt the band plane
            d = Euler((radians(58), radians(8), radians(24))).to_matrix() @ d
            if d.z < 0.02:
                d.z = -d.z + 0.03
        else:
            z = rng.uniform(0.015, 0.85) ** 1.35
            a = rng.uniform(0, 2 * pi)
            r = sqrt(max(0.0, 1 - z * z))
            d = Vector((cos(a) * r, sin(a) * r, z))
        d.normalize()
        radius = 190 + rng.uniform(-8, 12)
        size = rng.choice([0.10, 0.11, 0.12, 0.13, 0.15, 0.18, 0.22, 0.27, 0.33])
        p = d * radius
        m = Matrix.Translation(p) @ Matrix.Diagonal((size, size, size, 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m)
    star_ob = obj_from_bm('StarField', bm, M['star'], coll, smooth=True)
    # a few meteor streaks drawn in the desktop sky
    streaks = [((0.70, 0.93), (0.61, 0.865)), ((0.48, 0.90), (0.455, 0.86))]
    for i, (a, b) in enumerate(streaks):
        p1 = screen_ray(cam, a[0], a[1], 42)
        p2 = screen_ray(cam, b[0], b[1], 42)
        mid = (p1 + p2) * 0.5
        d = p2 - p1
        L = d.length
        bm = bmesh.new()
        mat = Matrix.Translation(mid) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4() @ Matrix.Diagonal((0.035, 0.035, L * 0.5, 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=mat)
        obj_from_bm(f'Meteor{i}', bm, M['spark'], coll, smooth=True)
    return star_ob


def build_sky_props(M, cam, sky_coll):
    moon = add_uvsphere('Moon', 4.4, screen_ray(cam, 0.845, 0.825, 120), M['moon'], sky_coll, u=48, v=24)
    moon.rotation_euler = (0.4, 0.2, 0.6)
    sun_mat = simple_mat('SunDisc', '#FFD8B2', rough=0.5, emission='#FFD8B2', emit_strength=9.0)
    sun = add_uvsphere('SunDisc', 3.6, screen_ray(cam, 0.865, 0.555, 150), sun_mat, sky_coll, u=40, v=20)
    return moon, sun


def build_fireflies(M, coll):
    rng = random.Random(888)
    # small glowing motes hovering over the orchard, river and well
    clusters = [(4.2, 0.8, 1.0, 15), (-1.6, -2.6, 0.7, 9), (1.4, -3.2, 0.9, 9), (-3.6, 1.5, 1.2, 7), (5.8, 2.2, 0.8, 7)]
    count = 0
    for cx, cy, ch, n in clusters:
        for k in range(n):
            x = cx + rng.gauss(0, 1.25)
            y = cy + rng.gauss(0, 1.0)
            z = top_height(x, y) + rng.uniform(0.45, 1.8) * ch
            ob = add_sphere(f'Firefly{count:02d}', rng.uniform(0.028, 0.048), (x, y, z), M['firefly'], coll, subdiv=1)
            count += 1


# ===========================================================================
# World and lights
# ===========================================================================

def build_world():
    scene = bpy.context.scene
    w = bpy.data.worlds.new('AerolithSky')
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    out.location = (900, 0)
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.name = 'WorldBG'
    bg.location = (650, 0)
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.location = (-900, 0)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location = (-700, 100)
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.name = 'SkyHeight'
    mr.location = (-500, 100)
    mr.clamp = True
    mr.inputs['From Min'].default_value = -0.04
    mr.inputs['From Max'].default_value = 0.36
    mr.inputs['To Min'].default_value = 0.0
    mr.inputs['To Max'].default_value = 1.0
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.name = 'SkyRamp'
    ramp.location = (-260, 100)
    cr = ramp.color_ramp
    while len(cr.elements) > 1:
        cr.elements.remove(cr.elements[-1])
    stops = [(0.0, '#FFC680'), (0.085, '#F8AC7E'), (0.19, '#D58F92'), (0.32, '#6E93B4'), (0.62, '#1F4E75')]
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = rgba(stops[0][1])
    for pos, col in stops[1:]:
        e = cr.elements.new(pos)
        e.color = rgba(col)
    nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    # directional glow
    sunvec = nt.nodes.new('ShaderNodeCombineXYZ')
    sunvec.name = 'SunVec'
    sunvec.location = (-420, -240)
    sunvec.inputs[0].default_value = 0.62
    sunvec.inputs[1].default_value = 0.72
    sunvec.inputs[2].default_value = 0.16
    dot = nt.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    dot.location = (-220, -240)
    nt.links.new(tc.outputs['Generated'], dot.inputs[0])
    nt.links.new(sunvec.outputs['Vector'], dot.inputs[1])
    mx = nt.nodes.new('ShaderNodeMath')
    mx.operation = 'MAXIMUM'
    mx.location = (-20, -240)
    mx.inputs[1].default_value = 0.0
    nt.links.new(dot.outputs['Value'], mx.inputs[0])
    pw = nt.nodes.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.name = 'GlowPower'
    pw.location = (160, -240)
    pw.inputs[1].default_value = 5.5
    nt.links.new(mx.outputs[0], pw.inputs[0])
    gg = nt.nodes.new('ShaderNodeMath')
    gg.operation = 'MULTIPLY'
    gg.name = 'GlowGain'
    gg.location = (330, -240)
    gg.inputs[1].default_value = 0.95
    nt.links.new(pw.outputs[0], gg.inputs[0])
    glow = nt.nodes.new('ShaderNodeMixRGB')
    glow.blend_type = 'MIX'
    glow.name = 'SkyGlow'
    glow.location = (510, 80)
    glow.inputs['Fac'].default_value = 0.0
    glow.inputs['Color1'].default_value = rgba('#E5A27E')
    glow.inputs['Color2'].default_value = rgba('#FFB264')
    glow.use_clamp = True
    nt.links.new(gg.outputs[0], glow.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], glow.inputs['Color1'])
    nt.links.new(glow.outputs['Color'], bg.inputs['Color'])
    return w


def _add_sun(name, direction_from, energy, color, angle, coll):
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy = energy
    ld.color = rgba(color)[:3]
    ld.angle = radians(angle)
    ob = bpy.data.objects.new(name, ld)
    d = Vector(direction_from).normalized()
    ob.location = d * 25.0
    ob.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    coll.objects.link(ob)
    return ob


def build_light_rig(coll):
    _add_sun('Key_Sun', (13, -13, 8), 4.6, '#FFAD68', 3.0, coll)
    _add_sun('Rim_Sun', (-12, 10, 9), 2.3, '#7FB9D8', 4.0, coll)
    ld = bpy.data.lights.new('Fill_Area', 'AREA')
    ld.energy = 45.0
    ld.color = rgba('#A9C8DD')[:3]
    ld.shape = 'DISK'
    ld.size = 12.0
    ob = bpy.data.objects.new('Fill_Area', ld)
    ob.location = (5.0, -18.0, 8.0)
    target = Vector((-1.0, 1.0, 2.0))
    ob.rotation_euler = (target - ob.location).to_track_quat('-Z', 'Y').to_euler()
    coll.objects.link(ob)


# ===========================================================================
# Cameras
# ===========================================================================

def build_cameras(coll, anchors):
    cams = {}
    cams['hero_desktop'] = make_camera('CAM_Hero_Desktop', (15.6, -34.5, 9.3), (-3.8, 0.8, 2.1), lens=37.5,
                                       aspect=(16, 9), coll=coll)
    cams['hero_mobile'] = make_camera('CAM_Hero_Mobile', (15.8, -35.0, 8.8), (-0.6, 0.4, 3.8), lens=34.0,
                                      aspect=(3, 4), coll=coll)
    # details (4:5 portrait)
    cams['detail_lantern'] = make_camera('CAM_Detail_Lantern', (3.6, -10.6, 6.7), (-3.45, 1.3, 5.15), lens=47.0,
                                         aspect=(4, 5), coll=coll)
    cams['detail_orchard'] = make_camera('CAM_Detail_Orchard', (10.2, -12.5, 6.6), (4.4, 0.6, 4.4), lens=40.0,
                                         aspect=(4, 5), coll=coll)
    cams['detail_stairs'] = make_camera('CAM_Detail_Stairs', (16.8, -12.5, 0.9), (9.0, -2.6, -0.3), lens=42.0,
                                        aspect=(4, 5), coll=coll)
    cams['detail_well'] = make_camera('CAM_Detail_Well', (6.3, -12.2, 4.9), (1.45, -3.2, 2.15), lens=48.0,
                                      aspect=(4, 5), coll=coll)
    # field notes (4:3 landscape)
    cams['note_airship'] = make_camera('CAM_Note_Airship', (15.8, -20.0, 10.6), (8.0, 1.4, 7.4), lens=54.0,
                                       aspect=(4, 3), coll=coll)
    cams['note_waterfall'] = make_camera('CAM_Note_Waterfall', (-13.5, -19.0, -0.8), (-5.2, -5.8, -1.6), lens=42.0,
                                         aspect=(4, 3), coll=coll)
    cams['note_bridge'] = make_camera('CAM_Note_Bridge', (4.4, -10.2, 4.0), (-0.9, -2.1, 1.2), lens=46.0,
                                      aspect=(4, 3), coll=coll)
    return cams


# ===========================================================================
# Main
# ===========================================================================

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'Aerolith'
    scene.render.engine = 'CYCLES'
    setup_cycles(scene, 128, use_gpu=True)
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0.1

    M = build_materials()
    P.init_globals(M)

    C = {n: get_coll(n) for n in ['Island', 'GroundCover', 'Water', 'House', 'Orchard', 'Stairs', 'Well',
                                  'Airship', 'Islets', 'Clouds', 'Sky', 'Stars', 'Fireflies', 'Lights', 'Cameras']}

    # ---- island and ground details -------------------------------------------
    island = build_island_mesh(M, C['Island'])
    build_underside_details(M, C['Island'])
    scatter_ground_cover(M, C['GroundCover'])
    L.build_water(M, C['Water'])
    L.build_path_lanterns(M, C['Island'])

    # ---- landmarks ------------------------------------------------------------
    house_root, house_anchors = L.build_lantern_house(M, C['House'])
    orchard_anchors, orchard_positions = L.build_orchard(M, C['Orchard'])
    stair_anchors = L.build_long_stair(M, C['Stairs'])
    well_root, well_anchors = L.build_star_well(M, C['Well'])
    mast_root, mast_top = L.build_mast(M, C['Orchard'])
    airship_root, air_anchors = L.build_airship(M, C['Airship'], mast_top)

    # warm lantern glow under the elder tree for dusk and night
    ld = bpy.data.lights.new('P_Orchard', 'POINT')
    ld.color = (1.0, 0.62, 0.3)
    ld.energy = 0.0
    ld.shadow_soft_size = 0.8
    ob = bpy.data.objects.new('P_Orchard', ld)
    ob.location = (3.85, 0.25, 4.1)
    C['Lights'].objects.link(ob)

    # extra warm lamp on the stair deck + porch glow for starfall
    ld = bpy.data.lights.new('P_Deck', 'POINT')
    ld.color = (1.0, 0.62, 0.3)
    ld.energy = 0.0
    ld.shadow_soft_size = 0.6
    ob = bpy.data.objects.new('P_Deck', ld)
    deck_p = L.edge_xy(-0.30, 1.08)
    ob.location = (deck_p[0] + 0.3, deck_p[1] - 0.4, -1.6)
    C['Lights'].objects.link(ob)

    # ---- floating islets --------------------------------------------------------
    leaf = [M['leaf_olive'], M['leaf_sun'], M['leaf_mid']]
    islet_specs = [
        ('Islet_West', (-8.9, -3.8, 0.9), 1.10, 1.31, {'tree': 'round', 'height': 2.15, 'radius': 0.92, 'mats': [M['leaf_olive'], M['leaf_sun']]}),
        ('Islet_East', (8.1, -5.3, -2.0), 1.35, 2.72, {'tree': 'pine', 'height': 2.8, 'radius': 0.8}),
        ('Islet_High', (5.7, 4.1, 6.0), 0.82, 3.91, {'tree': 'round', 'height': 2.0, 'radius': 0.86, 'mats': [M['leaf_blossom'], M['leaf_mid']]}),
        ('Islet_Low', (-4.8, -4.6, -4.6), 1.0, 5.23, {'tree': 'bush', 'radius': 0.58}),
        ('Islet_FarLeft', (-10.9, 1.6, 3.5), 0.75, 6.44, {'tree': 'pine', 'height': 2.3, 'radius': 0.66}),
        ('Islet_Droplet', (2.0, -8.6, -4.8), 0.56, 7.71, {'tree': 'bush', 'radius': 0.55}),
        ('Islet_BackRight', (9.4, 5.2, 1.8), 0.9, 8.52, {'tree': 'round', 'height': 2.0, 'radius': 0.82, 'mats': [M['leaf_mid'], M['leaf_sun']]}),
    ]
    for name, loc, scale, seed, spec in islet_specs:
        L.build_floating_islet(name, loc, scale, seed, spec, M, C['Islets'])

    # ---- sky, clouds, cameras ---------------------------------------------------
    build_world()
    build_light_rig(C['Lights'])
    build_clouds(M, C['Clouds'])
    bpy.context.view_layer.update()

    anchors = {}
    anchors.update(house_anchors)
    anchors.update(orchard_anchors)
    anchors.update(stair_anchors)
    anchors.update(well_anchors)
    anchors.update(air_anchors)

    cams = build_cameras(C['Cameras'], anchors)
    desk_cam = cams['hero_desktop']
    mob_cam = cams['hero_mobile']
    scene.camera = desk_cam

    cam_anchors = {'lantern_house': house_anchors['lantern_house'], 'hanging_orchard': orchard_anchors['orchard'],
                   'long_stair': stair_anchors['long_stair'], 'star_well': well_anchors['star_well']}

    build_birds(M, desk_cam, C['Sky'])
    build_stars(M, desk_cam, C['Stars'])
    moon, sun = build_sky_props(M, desk_cam, C['Sky'])
    build_fireflies(M, C['Fireflies'])
    bpy.context.view_layer.update()

    # default weather
    apply_mood('amber-hour', M)
    bpy.context.view_layer.update()

    # save
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    # metadata for the website
    def proj(cam, pts):
        from bpy_extras.object_utils import world_to_camera_view
        aw, ah = cam.get('aspect_w', 16), cam.get('aspect_h', 9)
        old = (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage)
        scene.render.resolution_x = int(round(aw * 120))
        scene.render.resolution_y = int(round(ah * 120))
        scene.render.resolution_percentage = 100
        bpy.context.view_layer.update()
        out = {}
        for k, v in pts.items():
            co = world_to_camera_view(scene, cam, Vector(v))
            out[k] = [round(co.x, 4), round(1.0 - co.y, 4), round(co.z, 3)]
        scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = old
        bpy.context.view_layer.update()
        return out

    meta = {
        'anchors': {k: [round(v.x, 3), round(v.y, 3), round(v.z, 3)] for k, v in cam_anchors.items()},
        'cameras': {k: {'loc': list(v.location), 'lens': v.data.lens, 'aspect': [v.get('aspect_w', 16), v.get('aspect_h', 9)]}
                    for k, v in cams.items()},
        'markers': {
            'desktop': proj(desk_cam, cam_anchors),
            'mobile': proj(mob_cam, cam_anchors),
        },
        'weathers': list(MOODS.keys()),
        'blend': BLEND_PATH,
    }
    with open(META_PATH, 'w') as f:
        json.dump(meta, f, indent=2)
    print('BUILD_DONE', BLEND_PATH)
    print('MARKERS', json.dumps(meta['markers'], indent=2))


if __name__ == '__main__':
    main()

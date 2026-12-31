"""Aerolith — hand-built landmarks: Lantern House, Hanging Orchard, Long Stair, Star Well, airship, water."""
import bpy
import bmesh
import math
import random
from math import sin, cos, pi, radians, sqrt, atan2, exp
from mathutils import Vector, Matrix, Euler
from al_common import (
    fbm, obj_from_bm, add_bevel, mesh_from_faces, bm_ico, bm_cone, add_cyl, add_sphere, add_uvsphere,
    add_box, add_rod, add_torus, add_curve_tube, add_empty, edge_xy, edge_factor, top_height,
    base_height, inside, polar_u, gauss, clamp, lerp, smoothstep, river_at, OUTLET, river_width, TH_LIP, ground,
    HOUSE_XY, HOUSE_Z, WELL_XY, WELL_Z, STAIR_TOP_XY, STAIR_TOP_Z, POND_XY, BODY_PROFILE, body_scale_at_depth,
    FOOTPATH, path_point,
)
import al_parts as P
from al_parts import add_blob, make_tree, make_pine, make_bush

FRONT_ANG = radians(-62)


def _point_light(name, loc, color, energy, radius=0.4, parent=None, coll=None):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.color = color
    ld.energy = energy
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _prism_x(name, x0, x1, section, mat, coll, parent=None):
    """Extrude a (y,z) polygon along X."""
    bm = bmesh.new()
    r0 = [bm.verts.new((x0, y, z)) for y, z in section]
    r1 = [bm.verts.new((x1, y, z)) for y, z in section]
    n = len(section)
    for i in range(n):
        bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    bm.faces.new(list(reversed(r0)))
    bm.faces.new(r1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(name, bm, mat, coll, parent=parent, smooth=False)
    add_bevel(ob, 0.035, 2, 40)
    return ob


def build_lantern_house(M, coll):
    root = add_empty('LanternHouse', (HOUSE_XY[0], HOUSE_XY[1], HOUSE_Z), coll)
    C = coll

    # ---- stepped stone plinth ------------------------------------------------
    add_cyl('House_PlinthA', 2.28, 2.28, 0.28, (0, 0, 0.14), M['stone'], C, parent=root, seg=36, bevel=0.05)
    add_cyl('House_PlinthB', 2.02, 1.98, 0.22, (0, 0, 0.39), M['stone'], C, parent=root, seg=36, bevel=0.04)

    # ---- tower ---------------------------------------------------------------
    add_cyl('House_StoneDrum', 1.62, 1.56, 1.28, (0, 0, 1.12), M['stone'], C, parent=root, seg=36, bevel=0.035)
    add_cyl('House_Tower', 1.42, 1.26, 2.78, (0, 0, 3.105), M['plaster'], C, parent=root, seg=36)
    add_torus('House_BeltA', 1.48, 0.085, (0, 0, 1.74), M['stone'], C, parent=root, mseg=40, sseg=8)
    add_torus('House_BeltB', 1.32, 0.07, (0, 0, 4.44), M['stone'], C, parent=root, mseg=40, sseg=8)

    # subtle corner buttress strips on the tower
    for k in range(6):
        a = k * pi / 3 + 0.15
        r = 1.38
        add_box(f'House_Buttress{k}', (0.15, 0.12, 2.55), (cos(a) * r, sin(a) * r, 3.08), M['stone'], C,
                parent=root, rot=(0, 0, a + pi / 2), bevel=0.025)

    # ---- windows -------------------------------------------------------------
    def tower_radius(z):
        return lerp(1.42, 1.26, clamp((z - 1.73) / 2.75))

    def window(name, angle_deg, z, radius, w=0.40, h=0.62, frame=None, parent=None):
        a = radians(angle_deg)
        rad = Vector((cos(a), sin(a), 0))
        rot = (0, 0, a + pi / 2)
        fm = frame or M['stone']
        add_box(name + '_frame', (w + 0.17, 0.11, h + 0.17), rad * (radius + 0.02) + Vector((0, 0, z)), fm, C,
                parent=parent or root, rot=rot, bevel=0.03)
        add_box(name + '_glass', (w, 0.045, h), rad * (radius + 0.085) + Vector((0, 0, z)), M['window'], C,
                parent=parent or root, rot=rot, bevel=0.0)
        add_box(name + '_mv', (0.045, 0.04, h), rad * (radius + 0.12) + Vector((0, 0, z)), M['wood'], C,
                parent=parent or root, rot=rot, bevel=0.0)
        add_box(name + '_mh', (w, 0.04, 0.045), rad * (radius + 0.12) + Vector((0, 0, z + 0.05)), M['wood'], C,
                parent=parent or root, rot=rot, bevel=0.0)
        add_box(name + '_sill', (w + 0.28, 0.19, 0.09), rad * (radius + 0.12) + Vector((0, 0, z - h / 2 - 0.10)),
                M['stone'], C, parent=parent or root, rot=rot, bevel=0.025)

    for i, (ang, z) in enumerate([(-112, 2.62), (-58, 2.66), (-4, 2.62), (-130, 3.74), (-76, 3.78), (-22, 3.74), (26, 3.5)]):
        window(f'House_WinLo{i}', ang, z, tower_radius(z))
    # arrow-slit windows on the stone drum
    for i, ang in enumerate([-102, -22]):
        window(f'House_WinDrum{i}', ang, 1.2, 1.58, w=0.18, h=0.46)
    # small round attic window just below the gallery
    a = radians(-120)
    rad = Vector((cos(a), sin(a), 0))
    add_cyl('House_Oculus_Frame', 0.24, 0.24, 0.10, rad * (tower_radius(4.18) + 0.03) + Vector((0, 0, 4.16)), M['stone'], C,
            parent=root, seg=24, rot=(pi / 2, 0, a + pi / 2))
    add_cyl('House_Oculus_Glass', 0.17, 0.17, 0.12, rad * (tower_radius(4.18) + 0.07) + Vector((0, 0, 4.16)), M['window'], C,
            parent=root, seg=24, rot=(pi / 2, 0, a + pi / 2), smooth=False)

    # ---- front door ----------------------------------------------------------
    a = FRONT_ANG
    rad = Vector((cos(a), sin(a), 0))
    tan = Vector((-sin(a), cos(a), 0))
    rot = (0, 0, a + pi / 2)
    add_box('House_DoorArch', (1.06, 0.22, 1.42), rad * 1.55 + Vector((0, 0, 1.15)), M['stone'], C, parent=root, rot=rot, bevel=0.07)
    add_box('House_Door', (0.78, 0.16, 1.22), rad * 1.63 + Vector((0, 0, 1.11)), M['wood'], C, parent=root, rot=rot, bevel=0.035)
    add_box('House_DoorInsetA', (0.52, 0.04, 0.44), rad * 1.72 + Vector((0, 0, 1.36)), M['wood_light'], C, parent=root, rot=rot, bevel=0.02)
    add_box('House_DoorInsetB', (0.52, 0.04, 0.40), rad * 1.72 + Vector((0, 0, 0.84)), M['wood_light'], C, parent=root, rot=rot, bevel=0.02)
    add_sphere('House_DoorKnob', 0.055, rad * 1.74 + tan * 0.25 + Vector((0, 0, 1.08)), M['brass'], C, parent=root, subdiv=2)
    # three entry steps
    for i in range(3):
        add_box(f'House_Step{i}', (1.28, 0.40, 0.15), rad * (2.28 + i * 0.35) + Vector((0, 0, 0.30 - i * 0.125)), M['stone'], C,
                parent=root, rot=rot, bevel=0.035)
    # door lantern on a wrought bracket
    bp = rad * 1.78 + tan * 0.70 + Vector((0, 0, 2.02))
    add_rod('House_DoorLampArm', rad * 1.4 + tan * 0.70 + Vector((0, 0, 2.18)), bp + Vector((0, 0, 0.14)), 0.028, M['iron'], C, parent=root)
    add_cyl('House_DoorLampCap', 0.02, 0.13, 0.10, bp + Vector((0, 0, 0.08)), M['iron'], C, parent=root, seg=6, smooth=False)
    add_sphere('House_DoorLamp', 0.105, bp, M['lantern'], C, parent=root, subdiv=2, scale=(1, 1, 1.25))

    # ---- gallery and railing ------------------------------------------------
    add_cyl('House_Gallery', 1.86, 1.86, 0.16, (0, 0, 4.55), M['stone'], C, parent=root, seg=40, bevel=0.04)
    for k in range(12):
        ang = k * 2 * pi / 12 + 0.13
        rv = Vector((cos(ang), sin(ang), 0))
        add_box(f'House_Corbel{k}', (0.18, 0.48, 0.18), rv * 1.66 + Vector((0, 0, 4.36)), M['stone'], C, parent=root,
                rot=(0, 0, ang + pi / 2), bevel=0.035)
    for k in range(16):
        ang = k * 2 * pi / 16
        add_cyl(f'House_RailPost{k}', 0.038, 0.038, 0.72, (cos(ang) * 1.73, sin(ang) * 1.73, 4.99), M['iron'], C, parent=root, seg=8)
    add_torus('House_RailTop', 1.73, 0.05, (0, 0, 5.35), M['iron'], C, parent=root, mseg=48, sseg=8)
    add_torus('House_RailMid', 1.73, 0.032, (0, 0, 5.02), M['iron'], C, parent=root, mseg=48, sseg=8)

    # ---- lantern room --------------------------------------------------------
    add_cyl('House_LanternBase', 1.22, 1.16, 0.32, (0, 0, 4.79), M['stone'], C, parent=root, seg=32, bevel=0.035)
    add_cyl('House_LanternFloor', 1.06, 1.06, 0.10, (0, 0, 4.99), M['brass_dark'], C, parent=root, seg=32)
    add_cyl('House_GlassRoom', 0.98, 0.98, 1.0, (0, 0, 5.52), M['glass'], C, parent=root, seg=32, cap=False)
    for k in range(8):
        ang = k * 2 * pi / 8 + pi / 8
        add_cyl(f'House_Mullion{k}', 0.045, 0.045, 1.02, (cos(ang) * 1.0, sin(ang) * 1.0, 5.52), M['iron'], C, parent=root, seg=8)
    add_torus('House_GlassRingLo', 1.0, 0.055, (0, 0, 5.01), M['iron'], C, parent=root, mseg=40, sseg=8)
    add_torus('House_GlassRingHi', 1.0, 0.06, (0, 0, 6.03), M['iron'], C, parent=root, mseg=40, sseg=8)
    # the lamp: a cluster of glowing glass volumes
    add_cyl('House_LampPedestal', 0.28, 0.2, 0.42, (0, 0, 5.22), M['brass'], C, parent=root, seg=20)
    add_sphere('House_LampGlobe', 0.36, (0, 0, 5.68), M['lamp'], C, parent=root, subdiv=3, scale=(1, 1, 1.22))
    add_sphere('House_LampCore', 0.17, (0, 0, 5.68), M['spark'], C, parent=root, subdiv=2, scale=(1, 1, 1.25))
    add_torus('House_LampCageA', 0.4, 0.025, (0, 0, 5.68), M['brass'], C, parent=root, rot=(pi / 2, 0, 0), mseg=32, sseg=8)
    add_torus('House_LampCageB', 0.4, 0.025, (0, 0, 5.68), M['brass'], C, parent=root, rot=(0, pi / 2, 0), mseg=32, sseg=8)

    # ---- conical roof --------------------------------------------------------
    add_torus('House_Eave', 1.43, 0.085, (0, 0, 6.07), M['iron_teal'], C, parent=root, mseg=44, sseg=8)
    add_cyl('House_Roof', 1.46, 0.035, 1.48, (0, 0, 6.79), M['roof'], C, parent=root, seg=36)
    add_cyl('House_RoofFinial', 0.045, 0.035, 0.52, (0, 0, 7.72), M['brass'], C, parent=root, seg=10)
    add_sphere('House_RoofBall', 0.11, (0, 0, 7.99), M['brass'], C, parent=root, subdiv=2)
    add_rod('House_VaneStem', (0, 0, 8.1), (0, 0, 8.5), 0.022, M['brass'], C, parent=root)
    add_box('House_VaneArrow', (0.62, 0.035, 0.05), (0.12, 0, 8.38), M['brass'], C, parent=root, rot=(0, 0.22, 0.4), bevel=0.0)
    add_box('House_VaneTail', (0.22, 0.035, 0.18), (0.46, 0.08, 8.55), M['brass'], C, parent=root, rot=(0, 0.22, 0.4), bevel=0.0)
    # tiny extra roof lucarne facing camera
    add_box('House_Dormer', (0.34, 0.34, 0.42), (-0.26, -0.78, 6.44), M['plaster'], C, parent=root, rot=(0, 0, 0.25), bevel=0.03)
    add_sphere('House_DormerWin', 0.115, (-0.27, -0.95, 6.45), M['window'], C, parent=root, subdiv=2, scale=(1, 0.35, 1.0))
    add_cyl('House_DormerRoof', 0.32, 0.02, 0.42, (-0.25, -0.80, 6.80), M['roof'], C, parent=root, seg=4, rot=(0, 0, 0.25 + pi / 4))

    # ---- attached keeper's cottage ------------------------------------------
    croot = add_empty('Cottage', (-2.08, 0.28, 0.0), C, parent=root, rot=(0, 0, radians(-14)))

    def cw(lx, ly, lz):
        return (lx, ly, lz)

    # stone footing + plaster body with gables
    add_box('Cottage_Footing', (2.62, 2.02, 0.34), cw(0, 0, 0.08), M['stone'], C, parent=croot, bevel=0.06)
    section = [(-0.9, 0.16), (0.9, 0.16), (0.9, 2.06), (0.0, 3.1), (-0.9, 2.06)]
    _prism_x('Cottage_Body', -1.24, 1.24, section, M['plaster'], C, parent=croot)
    # half-timber framing
    for k, lx in enumerate([-1.2, -0.02, 1.2]):
        add_box(f'Cottage_BeamV{k}', (0.13, 0.11, 1.96), cw(lx, -0.93, 1.10), M['wood'], C, parent=croot, bevel=0.02)
        add_box(f'Cottage_BeamVB{k}', (0.13, 0.11, 1.96), cw(lx, 0.93, 1.10), M['wood'], C, parent=croot, bevel=0.02)
    add_box('Cottage_BeamH', (2.5, 0.11, 0.13), cw(0, -0.93, 2.03), M['wood'], C, parent=croot, bevel=0.02)
    add_box('Cottage_BeamDiagA', (0.10, 0.10, 1.22), cw(-0.60, -0.935, 1.34), M['wood'], C, parent=croot, rot=(0, 0.68, 0), bevel=0.015)
    add_box('Cottage_BeamDiagB', (0.10, 0.10, 1.22), cw(0.60, -0.935, 1.34), M['wood'], C, parent=croot, rot=(0, -0.68, 0), bevel=0.015)

    # roof slabs
    roof_ang = atan2(1.10, 0.98)
    slope_len = sqrt(1.10 ** 2 + 0.98 ** 2) + 0.24
    for sgn, nm in [(1, 'Front'), (-1, 'Back')]:
        # slab center sits halfway between ridge and eave, pushed out by half thickness
        cy = sgn * 0.49
        cz = 2.63
        add_box(f'Cottage_Roof{nm}', (2.82, slope_len, 0.11), cw(0, cy, cz), M['roof'], C, parent=croot,
                rot=(-sgn * roof_ang, 0, 0), bevel=0.035)
        # ridge trim & parallel tile courses
        for j in range(1, 4):
            tt = j / 4.0
            yy = sgn * (0.03 + 0.92 * tt)
            zz = 3.14 - 1.015 * tt + 0.068
            add_box(f'Cottage_Tile{nm}{j}', (2.80, 0.055, 0.035), cw(0, yy, zz), M['iron_teal'], C, parent=croot,
                    rot=(-sgn * roof_ang, 0, 0), bevel=0.012)
    add_cyl('Cottage_Ridge', 0.075, 0.075, 2.86, cw(0, 0, 3.18), M['brass_dark'], C, parent=croot, rot=(0, pi / 2, 0), seg=12)
    for sx in (-1.42, 1.42):
        add_sphere(f'Cottage_RidgeFinial{sx}', 0.075, cw(sx, 0, 3.2), M['brass'], C, parent=croot, subdiv=2)

    # chimney + smoke
    add_box('Cottage_Chimney', (0.42, 0.42, 1.55), cw(-0.74, 0.36, 3.18), M['stone'], C, parent=croot, bevel=0.045)
    add_box('Cottage_ChimneyCap', (0.55, 0.55, 0.11), cw(-0.74, 0.36, 3.98), M['stone'], C, parent=croot, bevel=0.04)
    add_cyl('Cottage_ChimneyPot', 0.15, 0.12, 0.26, cw(-0.74, 0.36, 4.14), M['roof'], C, parent=croot, seg=14)
    for i, (dx, dz, dy, sc) in enumerate([(0.0, 4.48, 0.0, 0.26), (0.34, 4.86, 0.05, 0.34), (0.78, 5.30, 0.02, 0.42), (1.28, 5.78, -0.05, 0.46)]):
        add_blob(f'Cottage_Smoke{i}', cw(-0.74 + dx, 0.36 + dy, dz), (sc, sc * 0.9, sc * 0.78), M['cloud_soft'], C,
                 parent=croot, seed=7.3 + i, subdiv=2, rough=0.34)

    # cottage door and windows (front face is local -Y)
    add_box('Cottage_DoorFrame', (0.82, 0.10, 1.32), cw(0.62, -0.92, 0.80), M['stone'], C, parent=croot, bevel=0.035)
    add_box('Cottage_Door', (0.64, 0.12, 1.16), cw(0.62, -0.965, 0.76), M['wood'], C, parent=croot, bevel=0.03)
    add_sphere('Cottage_DoorKnob', 0.045, cw(0.86, -1.04, 0.78), M['brass'], C, parent=croot, subdiv=2)

    def cottage_window(name, lx, lz, w, h, parent=croot, face_y=-0.96):
        add_box(name + '_frame', (w + 0.16, 0.10, h + 0.16), cw(lx, face_y, lz), M['wood'], C, parent=parent, bevel=0.03)
        add_box(name + '_glass', (w, 0.04, h), cw(lx, face_y - 0.055, lz), M['window'], C, parent=parent, bevel=0.0)
        add_box(name + '_mv', (0.04, 0.035, h), cw(lx, face_y - 0.08, lz), M['wood_light'], C, parent=parent, bevel=0.0)
        add_box(name + '_mh', (w, 0.035, 0.04), cw(lx, face_y - 0.08, lz), M['wood_light'], C, parent=parent, bevel=0.0)
        add_box(name + '_sill', (w + 0.26, 0.2, 0.08), cw(lx, face_y - 0.04, lz - h / 2 - 0.11), M['stone'], C, parent=parent, bevel=0.025)

    cottage_window('Cottage_WinFrontA', -0.60, 1.38, 0.54, 0.58)
    cottage_window('Cottage_WinFrontB', -0.60, 0.52, 0.54, 0.26)
    cottage_window('Cottage_WinGable', 0.02, 2.52, 0.40, 0.42, face_y=-0.93)
    # flower box under the main window
    add_box('Cottage_FlowerBox', (0.72, 0.26, 0.20), cw(-0.60, -1.10, 0.94), M['wood'], C, parent=croot, bevel=0.03)
    for i in range(4):
        add_blob(f'Cottage_FlowerBoxLeaf{i}', cw(-0.90 + i * 0.2, -1.10, 1.08), (0.15, 0.13, 0.12), M['leaf_bush'], C,
                 parent=croot, seed=3.1 + i, subdiv=1, rough=0.3)
        add_sphere(f'Cottage_FlowerBloom{i}', 0.065, cw(-0.88 + i * 0.19, -1.17, 1.14), [M['flower_pink'], M['flower_white'], M['flower_pink'], M['flower_yellow']][i], C, parent=croot, subdiv=1)
    # side window facing camera-right
    # (simple warm panes on the +X gable)
    add_box('Cottage_SideWinFrame', (0.10, 0.76, 0.82), cw(1.26, 0.05, 1.35), M['wood'], C, parent=croot, bevel=0.03)
    add_box('Cottage_SideWinGlass', (0.04, 0.58, 0.62), cw(1.32, 0.05, 1.35), M['window'], C, parent=croot, bevel=0.0)
    add_box('Cottage_SideWinMV', (0.035, 0.04, 0.64), cw(1.345, 0.05, 1.35), M['wood_light'], C, parent=croot, bevel=0.0)
    add_box('Cottage_SideWinMH', (0.035, 0.60, 0.04), cw(1.345, 0.05, 1.35), M['wood_light'], C, parent=croot, bevel=0.0)

    # little wall lantern by cottage door
    add_box('Cottage_WallLantern', (0.11, 0.11, 0.18), cw(0.24, -1.04, 1.66), M['lantern'], C, parent=croot, bevel=0.025)
    add_cyl('Cottage_WallLanternCap', 0.02, 0.11, 0.08, cw(0.24, -1.04, 1.79), M['iron'], C, parent=croot, seg=6, smooth=False)

    # ---- practical lights ----------------------------------------------------
    _point_light('P_HouseLamp', (0, 0, 5.7), (1.0, 0.62, 0.3), 80.0, 0.5, parent=root, coll=C)
    _point_light('P_HouseDoor', (0.55, -1.55, 2.0), (1.0, 0.6, 0.3), 22.0, 0.25, parent=root, coll=C)
    # cottage door light
    p = croot.matrix_basis @ Vector((0.24, -1.25, 1.72))
    _point_light('P_CottageDoor', p, (1.0, 0.6, 0.3), 16.0, 0.25, parent=root, coll=C)

    bpy.context.view_layer.update()
    anchors = {
        'lantern_house': root.matrix_world @ Vector((0.5, -0.6, 5.6)),
        'lantern_roof': root.matrix_world @ Vector((0.1, -0.2, 7.9)),
    }
    return root, anchors


def build_orchard(M, coll, keepout_extra=None):
    C = coll
    anchors = {}
    leaf_sets = [
        [M['leaf_deep'], M['leaf_mid'], M['leaf_sun']],
        [M['leaf_mid'], M['leaf_sun'], M['leaf_olive']],
        [M['leaf_deep'], M['leaf_mid'], M['leaf_olive']],
        [M['leaf_olive'], M['leaf_sun'], M['leaf_mid']],
    ]
    blossom = [M['leaf_blossom'], M['leaf_mid']]

    # --- hero trees -----------------------------------------------------------
    elder_pts = P.make_tree('ElderTree', (3.72, 0.92, ground(3.72, 0.92)), height=5.5, radius=2.25, seed=11.0,
                            mats=leaf_sets[0], coll=C, trunk_radius=0.34, lean=(0.35, -0.1), lanterns=True,
                            subdiv=3, blobs=8, tufts=9)
    anchors['orchard'] = Vector((3.8, 0.8, ground(3.8, 0.8) + 4.2))
    P.make_tree('CompanionTree', (1.85, 2.95, ground(1.85, 2.95)), height=4.3, radius=1.65, seed=23.0,
                mats=leaf_sets[1], coll=C, trunk_radius=0.24, lean=(-0.25, 0.1), subdiv=2, blobs=6, tufts=6)
    P.make_tree('BlossomTree', (5.05, 2.75, ground(5.05, 2.75)), height=3.9, radius=1.65, seed=31.0,
                mats=blossom, coll=C, trunk_radius=0.21, lean=(0.25, 0.2), subdiv=3, blobs=6, tufts=7)
    P.make_tree('CliffTree', (6.9, -1.15, ground(6.9, -1.15)), height=4.7, radius=1.85, seed=37.0,
                mats=leaf_sets[2], coll=C, trunk_radius=0.27, lean=(0.95, -0.6), subdiv=3, blobs=7, tufts=7)
    P.make_tree('LittleBlossom', (-0.95, 3.55, ground(-0.95, 3.55)), height=3.2, radius=1.25, seed=41.0,
                mats=blossom, coll=C, trunk_radius=0.17, lean=(0.15, 0.15), subdiv=2, blobs=5, tufts=5)

    # --- fruit orchard rows ----------------------------------------------------
    fruit_spots = [
        (4.55, -1.35, 2.9, 1.10, 'red'), (5.45, -1.85, 3.05, 1.15, 'gold'), (5.65, -0.35, 3.15, 1.15, 'red'),
        (6.25, 0.65, 3.0, 1.10, 'gold'), (4.55, 1.65, 2.85, 1.05, 'red'), (3.45, -1.45, 2.7, 1.0, 'gold'),
        (6.55, 1.8, 3.2, 1.2, 'red'), (4.85, 3.85, 3.2, 1.2, 'gold'), (2.8, -2.2, 2.65, 0.98, 'red'),
    ]
    for i, (x, y, h, r, fruit) in enumerate(fruit_spots):
        P.make_tree(f'OrchardTree{i}', (x, y, ground(x, y) - 0.05), height=h, radius=r, seed=50.0 + i * 3.7,
                    mats=leaf_sets[i % len(leaf_sets)], coll=C, trunk_radius=0.14 + 0.02 * (i % 3),
                    fruit_mat=M['red'] if fruit == 'red' else M['gold_fruit'], subdiv=2, blobs=5, tufts=4,
                    lean=(0.12 * sin(i * 2.1), 0.1 * cos(i * 1.7)))

    # --- cypress-like tall trees framing the house ----------------------------
    for i, (x, y, h, r) in enumerate([(-5.9, 3.25, 5.2, 0.85), (-1.15, 4.05, 4.7, 0.78), (0.2, 4.35, 5.5, 0.9)]):
        P.make_tree(f'Cypress{i}', (x, y, ground(x, y)), height=h, radius=r, seed=70.0 + i * 2.9,
                    mats=[M['leaf_deep'], M['leaf_mid']], coll=C, style='tall', trunk_radius=0.15,
                    subdiv=2, blobs=6, tufts=6, lean=(0.08 * sin(i), 0.08 * cos(i)))

    # --- pines on the back ridge ----------------------------------------------
    pines = [(-6.8, 1.3, 5.8, 1.55), (-7.2, -0.4, 4.7, 1.35), (-0.8, 5.55, 5.9, 1.6), (2.2, 5.05, 6.2, 1.65),
             (5.5, 5.2, 5.7, 1.5), (8.45, 2.75, 4.9, 1.35), (-4.4, 4.5, 5.2, 1.45), (-2.9, 5.4, 4.5, 1.25),
             (7.9, -0.65, 4.4, 1.25)]
    for i, (x, y, h, r) in enumerate(pines):
        P.make_pine(f'Pine{i}', (x, y, ground(x, y) - 0.08), h, r, seed=100.0 + i * 2.3, mat=M['leaf_pine'], coll=C,
                    trunk_mat=M['bark'], tiers=6)

    # --- forest fill on the back / left / right -------------------------------
    rng = random.Random(4107)
    avoid = [
        (HOUSE_XY[0], HOUSE_XY[1], 4.3), (WELL_XY[0], WELL_XY[1], 3.3), (STAIR_TOP_XY[0], STAIR_TOP_XY[1], 2.0),
        (3.72, 0.92, 3.0), (1.85, 2.95, 2.5), (5.05, 2.75, 2.5), (6.9, -1.15, 2.4), (POND_XY[0], POND_XY[1], 2.6),
    ]
    fruit_clear = [(s[0], s[1], 1.55) for s in fruit_spots] + [(x, y, 1.4) for x, y, *_ in [(-5.9, 3.25), (-1.15, 4.05), (0.2, 4.35)]]
    placed = []
    tries = 0
    count = 0
    while count < 20 and tries < 600:
        tries += 1
        x = rng.uniform(-8.8, 8.8)
        y = rng.uniform(-4.0, 6.6)
        if not inside(x, y, 0.89):
            continue
        if any((x - a[0]) ** 2 + (y - a[1]) ** 2 < a[2] ** 2 for a in avoid):
            continue
        if any((x - a[0]) ** 2 + (y - a[1]) ** 2 < a[2] ** 2 for a in fruit_clear):
            continue
        if any((x - px) ** 2 + (y - py) ** 2 < 1.75 ** 2 for px, py in placed):
            continue
        # keep the foreground cliff lip open near the stairs
        if y < -3.0 and x > 3.0:
            continue
        placed.append((x, y))
        if rng.random() < 0.30 and y > 2.0:
            P.make_pine(f'ForestPine{count}', (x, y, ground(x, y) - 0.08), rng.uniform(4.2, 5.8), rng.uniform(1.15, 1.5),
                        seed=200.0 + tries * 0.37, mat=M['leaf_pine'], coll=C, trunk_mat=M['bark'], tiers=6)
        else:
            h = rng.uniform(3.2, 4.8)
            P.make_tree(f'ForestTree{count}', (x, y, ground(x, y)), height=h, radius=h * rng.uniform(0.32, 0.40),
                        seed=300.0 + tries * 0.73, mats=leaf_sets[count % len(leaf_sets)], coll=C,
                        trunk_radius=0.15 + 0.02 * (count % 3), subdiv=2, blobs=6, tufts=4,
                        lean=(rng.uniform(-0.25, 0.25), rng.uniform(-0.2, 0.2)))
        count += 1

    # --- edge / cliff-side shrubs & bushes ------------------------------------
    bush_specs = [(2.2, 0.05), (2.85, 0.75), (0.95, 1.0), (4.3, 3.15), (5.85, 3.45), (6.15, 2.3), (3.1, 2.35),
                  (-0.5, 0.45), (-1.25, 0.1), (-0.25, 3.6), (0.95, 4.0), (-4.6, 0.5), (-5.35, 0.9), (-1.7, 2.7),
                  (2.7, -0.9), (3.0, -3.95), (0.35, -4.3), (-3.6, -4.0), (-4.6, -2.9), (7.25, -2.4), (5.3, 4.0),
                  (-6.1, 2.3), (6.4, -3.2)]
    for i, (x, y) in enumerate(bush_specs):
        if not inside(x, y, 0.92):
            continue
        P.make_bush(f'Bush{i}', (x, y, ground(x, y) - 0.04), 0.42 + 0.16 * sin(i * 1.7), seed=400.0 + i * 1.9,
                    mats=[M['leaf_bush'], M['leaf_mid'], M['leaf_olive']], coll=C)
    return anchors, placed + [(s[0], s[1]) for s in fruit_spots]


def build_water(M, coll):
    """River, pond, waterfall, bridge, mist and stepping-stone footpath."""
    C = coll
    # ---- river ribbon --------------------------------------------------------
    samples = 44
    cols = 5
    verts, faces = [], []
    for i in range(samples):
        t = i / (samples - 1)
        p, tan, _ = river_at(t)
        nrm = Vector((-tan.y, tan.x, 0.0))
        w = river_width(t)
        for j in range(cols):
            s = (j / (cols - 1)) * 2 - 1  # -1..1
            x = p.x + nrm.x * s * w * 0.5
            y = p.y + nrm.y * s * w * 0.5
            z = top_height(x, y) + 0.085 - 0.025 * (s * s)
            verts.append((x, y, z))
    for i in range(samples - 1):
        for j in range(cols - 1):
            a = i * cols + j
            b = (i + 1) * cols + j
            faces.append((a, a + 1, b + 1, b))
    river = mesh_from_faces('River', verts, faces, M['water'], C, smooth=True)
    # little pebbles along the banks
    rng = random.Random(77)
    for i in range(22):
        t = rng.uniform(0.08, 0.93)
        p, tan, _ = river_at(t)
        nrm = Vector((-tan.y, tan.x, 0.0))
        sgn = -1 if i % 2 else 1
        off = river_width(t) * 0.5 + rng.uniform(0.10, 0.35)
        x, y = p.x + nrm.x * off * sgn, p.y + nrm.y * off * sgn
        if not inside(x, y, 0.96):
            continue
        r = rng.uniform(0.12, 0.32)
        P.add_blob(f'RiverStone{i}', (x, y, top_height(x, y) + r * 0.18), (r * 1.25, r, r * 0.6), M['stone'], C,
                   seed=500.0 + i, subdiv=1, rough=0.32, rot_z=rng.uniform(0, 3))

    # ---- pond ----------------------------------------------------------------
    pc = Vector((POND_XY[0], POND_XY[1], 0))
    pond_z = top_height(POND_XY[0], POND_XY[1]) + 0.085
    add_cyl('Pond', 1.32, 1.32, 0.05, (pc.x, pc.y, pond_z), M['water'], C, seg=48, smooth=True, scale=(1.0, 0.95, 1.0))
    # overlap river start with a rounded pool lip
    add_sphere('Pond_Lip', 0.73, (pc.x + 0.5, pc.y - 0.2, pond_z + 0.01), M['water'], C, subdiv=3, scale=(1.3, 1.0, 0.08))
    # lily pads
    for i, (dx, dy, r) in enumerate([(0.55, 0.35, 0.20), (-0.35, -0.45, 0.16), (0.2, -0.6, 0.13), (-0.55, 0.35, 0.18)]):
        ang = rng.uniform(0, 6)
        add_cyl(f'LilyPad{i}', r, r * 0.92, 0.025, (pc.x + dx, pc.y + dy, pond_z + 0.045), M['leaf_sun'], C, seg=18, bevel=0.008, rot=(0, 0, ang))
        if i < 2:
            add_sphere(f'LilyBloom{i}', 0.07, (pc.x + dx + 0.04, pc.y + dy - 0.02, pond_z + 0.11), M['flower_pink'], C, subdiv=1, scale=(1, 1, 0.7))

    # ---- waterfall -----------------------------------------------------------
    th = TH_LIP
    rim_xy = Vector((OUTLET[0], OUTLET[1], 0))
    radial = Vector((cos(th), sin(th), 0))
    tangent = Vector((-sin(th), cos(th), 0))
    top_z = top_height(OUTLET[0], OUTLET[1]) + 0.07
    L = 5.4
    rows, ccols = 22, 7
    wverts, wfaces = [], []
    for i in range(rows):
        t = i / (rows - 1)
        # arcing slightly outwards and accelerating downwards
        out = 0.10 + 1.05 * (t ** 1.55)
        z = top_z - L * (t ** 1.22)
        center = rim_xy + radial * out
        w = (0.86 + 0.95 * (t ** 1.25))
        for j in range(ccols):
            s = (j / (ccols - 1)) * 2 - 1
            bulge = 0.10 * (1 - s * s) * (0.3 + t)
            # gentle side-to-side wobble
            wob = 0.06 * sin(t * 9.0 + s * 2.0) * t
            x = center.x + tangent.x * (s * w * 0.5 + wob) + radial.x * bulge
            y = center.y + tangent.y * (s * w * 0.5 + wob) + radial.y * bulge
            wverts.append((x, y, z))
    for i in range(rows - 1):
        for j in range(ccols - 1):
            a = i * ccols + j
            b = (i + 1) * ccols + j
            wfaces.append((a, a + 1, b + 1, b))
    waterfall = mesh_from_faces('Waterfall', wverts, wfaces, M['waterfall'], C, smooth=True)
    sol = waterfall.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = 0.06
    sol.offset = 0.0

    # a narrower outer veil to give depth
    wverts2, wfaces2 = [], []
    for i in range(rows):
        t = i / (rows - 1)
        out = 0.03 + 0.72 * (t ** 1.65)
        z = top_z - 0.05 - (L - 0.6) * (t ** 1.28)
        center = rim_xy + radial * out + tangent * (0.22 * sin(t * 4.0))
        w = 1.25 + 1.15 * (t ** 1.35)
        for j in range(4):
            s = (j / 3) * 2 - 1
            x = center.x + tangent.x * s * w * 0.5
            y = center.y + tangent.y * s * w * 0.5
            wverts2.append((x, y, z))
    for i in range(rows - 1):
        for j in range(3):
            a = i * 4 + j
            b = (i + 1) * 4 + j
            wfaces2.append((a, a + 1, b + 1, b))
    veil = mesh_from_faces('Waterfall_Veil', wverts2, wfaces2, M['waterfall'], C, smooth=True)
    sol2 = veil.modifiers.new('Solidify', 'SOLIDIFY')
    sol2.thickness = 0.03

    # lip stones framing the fall
    for sgn in (-1, 1):
        p = rim_xy + tangent * (sgn * 0.62) - radial * 0.12
        P.add_blob(f'FallLipStone{sgn}', (p.x, p.y, top_z - 0.1), (0.36, 0.45, 0.34), M['stone'], C, seed=31.2 + sgn, subdiv=2, rough=0.3)
    # mist / spray at the bottom of the falls
    base_c = rim_xy + radial * (1.1 + 0.45) + Vector((0, 0, top_z - L + 0.2))
    mist_specs = [(0, 0, 0, 0.72), (0.55, 0.15, -0.15, 0.55), (-0.5, -0.1, -0.1, 0.6), (0.15, -0.3, -0.35, 0.7),
                  (0.95, 0.4, 0.05, 0.48), (-0.25, 0.45, 0.12, 0.5), (0.25, 0.7, 0.22, 0.42)]
    for i, (dx, dy, dz, sc) in enumerate(mist_specs):
        m = base_c + radial * dx + tangent * dy + Vector((0, 0, dz))
        add_blob(f'FallMist{i}', m, (sc * 1.2, sc * 1.0, sc * 0.62), M['cloud_soft'], C, seed=600.0 + i * 1.3, subdiv=2, rough=0.36)

    # ---- footbridge ----------------------------------------------------------
    # choose the river location nearest to mid path
    bt = 0.46
    bp, btan, _ = river_at(bt)
    bn = Vector((-btan.y, btan.x, 0.0))  # across the stream
    bank_a = Vector((bp.x - bn.x * 1.05, bp.y - bn.y * 1.05, 0))
    bank_b = Vector((bp.x + bn.x * 1.05, bp.y + bn.y * 1.05, 0))
    za = top_height(bank_a.x, bank_a.y)
    zb = top_height(bank_b.x, bank_b.y)
    z_mid = max(za, zb) + 0.46
    n_planks = 9
    rot_b = atan2(bn.y, bn.x)
    for i in range(n_planks):
        s = (i / (n_planks - 1)) * 2 - 1
        off = s * 1.02
        cx = bp.x + bn.x * off
        cy = bp.y + bn.y * off
        arch = cos(s * pi / 2) * 0.34
        zc = lerp((za + zb) * 0.5, z_mid, arch / 0.34) if False else (za + zb) * 0.5 + 0.12 + arch
        add_box(f'Bridge_Plank{i}', (0.215, 0.74, 0.085), (cx, cy, zc), M['wood_light'] if i % 3 else M['wood'], C,
                rot=(0, radians(-9 * s), rot_b), bevel=0.022)
    # rails: posts + curved top rails
    for side in (-1, 1):
        flow_off = side * 0.36
        rail_pts = []
        for i in range(7):
            s = (i / 6) * 2 - 1
            off = s * 1.04
            cx = bp.x + bn.x * off + btan.x * flow_off
            cy = bp.y + bn.y * off + btan.y * flow_off
            arch = cos(s * pi / 2) * 0.34
            zc = (za + zb) * 0.5 + 0.12 + arch
            if i in (0, 3, 6):
                add_cyl(f'Bridge_Post{side}_{i}', 0.048, 0.055, 0.86, (cx, cy, zc + 0.41), M['wood'], C, seg=9)
                add_sphere(f'Bridge_PostCap{side}_{i}', 0.07, (cx, cy, zc + 0.86), M['wood_light'], C, subdiv=1)
            rail_pts.append((cx, cy, zc + 0.8))
        add_curve_tube(f'Bridge_Rail{side}', rail_pts, 0.042, M['wood_light'], C)
        # lower mid rail as a simple second tube
        add_curve_tube(f'Bridge_RailLow{side}', [(x, y, z - 0.38) for x, y, z in rail_pts], 0.03, M['wood'], C)

    # ---- stepping stones along the footpath ----------------------------------
    rng2 = random.Random(808)
    for i in range(17):
        t = (i + 0.5) / 17
        x, y = path_point(t)
        # skip stones on the bridge itself
        if abs((Vector((x, y, 0)) - Vector((bp.x, bp.y, 0))).dot(bn)) < 1.15 and abs((Vector((x, y, 0)) - Vector((bp.x, bp.y, 0))).dot(btan)) < 0.6:
            continue
        x += rng2.uniform(-0.14, 0.14)
        y += rng2.uniform(-0.14, 0.14)
        r = rng2.uniform(0.26, 0.38)
        add_cyl(f'PathStone{i}', r, r * 0.94, 0.09, (x, y, top_height(x, y) + 0.035), M['stone'], C, seg=12,
                bevel=0.02, rot=(0, 0, rng2.uniform(0, 3)), smooth=True)
    return waterfall, waterfall


def build_path_lanterns(M, coll):
    """Small hand lanterns along the path, by the bridge and around the star well."""
    C = coll
    spots = [(path_point(0.08), 0.9), (path_point(0.97), 0.85), (path_point(0.62), 0.8)]
    # add two custom spots framing the bridge
    bp, btan, _ = river_at(0.46)
    bn = Vector((-btan.y, btan.x, 0.0))
    for sx, sy in [(bp.x - bn.x * 1.55 - btan.x * 0.75, bp.y - bn.y * 1.55 - btan.y * 0.75),
                   (bp.x + bn.x * 1.55 + btan.x * 0.75, bp.y + bn.y * 1.55 + btan.y * 0.75),
                   (bp.x + bn.x * 1.6 - btan.x * 0.6, bp.y + bn.y * 1.6 - btan.y * 0.6)]:
        spots.append(((sx, sy), 0.82))
    for i, ((x, y), h) in enumerate(spots):
        if not inside(x, y, 0.95):
            continue
        z = top_height(x, y)
        # little 3-sided wooden post
        add_box(f'PathLamp_Post{i}', (0.075, 0.075, h), (x, y, z + h * 0.5), M['wood'], C, bevel=0.02)
        add_box(f'PathLamp_Arm{i}', (0.38, 0.065, 0.065), (x + 0.14, y, z + h - 0.06), M['wood'], C, bevel=0.02)
        add_box(f'PathLamp_Cap{i}', (0.2, 0.2, 0.045), (x + 0.26, y, z + h - 0.11), M['iron'], C, bevel=0.015)
        add_box(f'PathLamp_Glow{i}', (0.13, 0.13, 0.2), (x + 0.26, y, z + h - 0.235), M['lantern'], C, bevel=0.025)
        add_box(f'PathLamp_Base{i}', (0.17, 0.17, 0.035), (x + 0.26, y, z + h - 0.355), M['iron'], C, bevel=0.012)


def build_long_stair(M, coll):
    """A weathered stair hugging the south-east cliff, ending at a diving platform above the clouds."""
    C = coll
    anchors = {}
    th_top = atan2(STAIR_TOP_XY[1] / 8.2, STAIR_TOP_XY[0] / 10.6)  # ~ -0.75
    # approach steps across the plateau lip
    for i in range(5):
        t = i / 4.0
        th = th_top + 0.035 * t
        u = lerp(0.80, 0.985, t)
        x, y = edge_xy(th, u)
        z = STAIR_TOP_Z - 0.02 - i * 0.165
        add_box(f'Stair_Approach{i}', (0.92, 0.74, 0.24), (x, y, z - 0.10), M['stone'], C,
                rot=(0, 0, th), bevel=0.045)

    n = 21
    th0, th1 = th_top + 0.02, -0.20
    z0 = STAIR_TOP_Z - 0.04 - 5 * 0.165
    z1 = -2.55
    step_positions = []
    for i in range(n):
        t = i / (n - 1)
        th = lerp(th0, th1, t)
        z = lerp(z0, z1, t)
        rim = top_height(*edge_xy(th, 0.985))
        depth = max(0.25, rim - z + 0.28)
        s = body_scale_at_depth(depth) + 0.05 + 0.035 * sin(t * pi)      # slightly proud of the cliff
        x, y = edge_xy(th, s)
        # tilt each step a little so it feels hand-cut
        tilt = radians(-8 + 4 * sin(i * 1.3))
        add_box(f'Stair_Step{i}', (1.12, 0.64, 0.25), (x, y, z), M['stone'], C,
                rot=(0, tilt, th), bevel=0.05)
        step_positions.append((Vector((x, y, z)), th, s, depth))
        # little support corbel under every other step
        if i % 2 == 0:
            inner = edge_xy(th, s - 0.42)
            outer = edge_xy(th, s + 0.02)
            add_box(f'Stair_Corbel{i}', (0.52, 0.34, 0.26), ((inner[0] + outer[0]) * 0.5, (inner[1] + outer[1]) * 0.5, z - 0.22),
                    M['stone'], C, rot=(0, tilt, th), bevel=0.04)

    # rope / iron handrail on the outside edge
    rail_pts = []
    for i, (pos, th, s, depth) in enumerate(step_positions):
        if i % 3 == 0 or i == n - 1:
            outer = edge_xy(th, s + 0.47)
            p = Vector((outer[0], outer[1], pos.z + 0.12))
            z_base = top_height(*edge_xy(th, 0.985)) - 2.0  # approximate, post goes down into the rock/cloud
            # anchor post from step up to railing height
            add_cyl(f'Stair_Post{i}', 0.055, 0.045, 0.95, (p.x, p.y, p.z + 0.42), M['wood'], C, seg=9)
            add_sphere(f'Stair_PostCap{i}', 0.075, (p.x, p.y, p.z + 0.9), M['brass'], C, subdiv=1)
            rail_pts.append((p.x, p.y, p.z + 0.82))
        else:
            outer = edge_xy(th, s + 0.47)
            rail_pts.append((outer[0], outer[1], pos.z + 0.94))
    add_curve_tube('Stair_Rail', rail_pts, 0.038, M['wood_light'], C)
    # a lower rope for visual density
    add_curve_tube('Stair_RailLow', [(x, y, z - 0.30) for x, y, z in rail_pts], 0.026, M['wood'], C)

    # ---- diving platform -----------------------------------------------------
    pos, th, s, depth = step_positions[-1]
    end_z = pos.z - 0.02
    radial = Vector((cos(th), sin(th), 0))
    tang = Vector((-sin(th), cos(th), 0))
    deck_c = Vector((pos.x, pos.y, end_z)) + radial * 1.05
    # deck planks
    for k in range(5):
        off = (k - 2) * 0.24
        c = deck_c + tang * off
        add_box(f'Stair_DeckPlank{k}', (1.78, 0.22, 0.085), (c.x, c.y, end_z), M['wood_light'] if k % 2 else M['wood'], C,
                rot=(0, radians(-2), th), bevel=0.025)
    # cross beams underneath
    for k, along in enumerate((-0.65, 0.0, 0.65)):
        c = deck_c + radial * along
        add_box(f'Stair_DeckBeam{k}', (0.16, 1.32, 0.14), (c.x, c.y, end_z - 0.11), M['wood'], C, rot=(0, 0, th), bevel=0.025)
    # diagonal struts back into the cliff
    _ca = edge_xy(th, s - 0.15)
    cliff_anchor = Vector((_ca[0], _ca[1], end_z - 1.15))
    for sgn in (-1, 1):
        c = deck_c + tang * (sgn * 0.5) + radial * 0.25
        add_rod(f'Stair_Strut{sgn}', c + Vector((0, 0, -0.16)), cliff_anchor + tang * (sgn * 0.5), 0.075, M['wood'], C, r2=0.06)
    # springboard
    board_start = deck_c + radial * 0.95
    board_end = board_start + radial * 1.05 + Vector((0, 0, 0.10))
    bmid = (board_start + board_end) * 0.5
    add_box('Stair_Springboard', (1.35, 0.58, 0.075), (bmid.x, bmid.y, bmid.z), M['wood_light'], C,
            rot=(0, radians(-5.5), th), bevel=0.035)
    add_box('Stair_SpringboardTip', (0.20, 0.60, 0.085), (board_end.x, board_end.y, board_end.z + 0.01), M['orange'], C,
            rot=(0, radians(-5.5), th), bevel=0.03)
    # posts and lanterns at the deck corners
    for sgn in (-1, 1):
        c = deck_c + tang * (sgn * 0.58) - radial * 0.72
        add_cyl(f'Stair_DeckPost{sgn}', 0.055, 0.05, 1.15, (c.x, c.y, end_z + 0.52), M['wood'], C, seg=9)
        add_cyl(f'Stair_DeckPostCap{sgn}', 0.11, 0.03, 0.1, (c.x, c.y, end_z + 1.14), M['iron'], C, seg=8, smooth=False)
        add_sphere(f'Stair_DeckLamp{sgn}', 0.10, (c.x, c.y, end_z + 1.27), M['lantern'], C, subdiv=2)
    # a little rope ladder disappearing into the cloud
    lad_top = deck_c + radial * 0.72 - tang * 0.2
    for sgn in (-1, 1):
        p1 = lad_top + tang * (sgn * 0.19) + Vector((0, 0, 0.0))
        add_rod(f'Stair_LadderRail{sgn}', p1, p1 + Vector((0.05, -0.04, -1.45)), 0.028, M['wood_light'], C)
    for k in range(4):
        p = lad_top + Vector((0.02 + k * 0.012, -0.014 * k, -0.28 - k * 0.30))
        add_rod(f'Stair_LadderRung{k}', p - tang * 0.2, p + tang * 0.2, 0.024, M['wood_light'], C)

    midpos, midth, ms, _ = step_positions[n // 2]
    anchors['long_stair'] = Vector((midpos.x, midpos.y, midpos.z + 0.5))
    anchors['stairs_landing'] = Vector((midpos.x, midpos.y - 0.3, midpos.z + 1.6))
    return anchors


def build_star_well(M, coll):
    C = coll
    root = add_empty('StarWell', (WELL_XY[0], WELL_XY[1], WELL_Z), C)
    anchors = {}
    # plaza floor
    add_cyl('Well_Plaza', 2.18, 2.12, 0.12, (0, 0, 0.0), M['stone'], C, parent=root, seg=40, bevel=0.045)
    # ring of irregular flagstones set into the grass around the plaza
    rng = random.Random(919)
    for k in range(13):
        a = k * 2 * pi / 13 + 0.2
        rr = 2.35 + 0.12 * sin(k * 2.2)
        x, y = cos(a) * rr, sin(a) * rr
        z = top_height(WELL_XY[0] + x, WELL_XY[1] + y) - WELL_Z + 0.025
        r = rng.uniform(0.26, 0.40)
        add_cyl(f'Well_Flag{k}', r, r * 0.9, 0.085, (x, y, z), M['stone'], C, parent=root, seg=9, bevel=0.025,
                rot=(0, 0, rng.uniform(0, 3)))
    # well wall: 12 stone blocks with capstones
    nblk = 12
    for k in range(nblk):
        a = k * 2 * pi / nblk + pi / 12
        r = 0.96
        add_box(f'Well_Block{k}', (0.505, 0.38, 0.68), (cos(a) * r, sin(a) * r, 0.37), M['stone'], C, parent=root,
                rot=(0, 0, a + pi / 2), bevel=0.055)
        a2 = k * 2 * pi / nblk
        add_box(f'Well_Cap{k}', (0.57, 0.47, 0.13), (cos(a2) * 1.0, sin(a2) * 1.0, 0.755), M['stone'], C, parent=root,
                rot=(0, 0, a2 + pi / 2), bevel=0.045)
    add_cyl('Well_Water', 0.74, 0.74, 0.06, (0, 0, 0.60), M['water_well'], C, parent=root, seg=36)
    add_sphere('Well_GlowOrb', 0.24, (0, 0, 0.59), M['core'], C, parent=root, subdiv=3, scale=(1, 1, 0.25))
    # brass armillary
    cz = 2.28
    for sx in (-1, 1):
        add_cyl(f'Well_Post{sx}', 0.062, 0.052, 1.55, (sx * 1.08, 0.0, 1.52), M['brass'], C, parent=root, seg=12)
        add_sphere(f'Well_PostFinial{sx}', 0.095, (sx * 1.08, 0.0, 2.33), M['brass'], C, parent=root, subdiv=2)
        add_box(f'Well_PostFoot{sx}', (0.34, 0.27, 0.14), (sx * 1.08, 0.0, 0.80), M['stone'], C, parent=root, bevel=0.04)
    add_torus('Well_RingOuter', 1.10, 0.052, (0, 0, cz), M['brass'], C, parent=root, rot=(pi / 2, 0, 0), mseg=56, sseg=10)
    add_torus('Well_RingEcliptic', 0.90, 0.045, (0, 0, cz), M['brass'], C, parent=root, rot=(pi / 2 + radians(21), radians(12), 0), mseg=52, sseg=10)
    add_torus('Well_RingMeridian', 0.72, 0.04, (0, 0, cz), M['brass'], C, parent=root, rot=(radians(72), radians(8), radians(17)), mseg=48, sseg=10)
    add_torus('Well_RingTilt', 0.52, 0.034, (0, 0, cz), M['brass_dark'], C, parent=root, rot=(radians(36), radians(58), radians(22)), mseg=44, sseg=9)
    # central crystal & orbit dots
    add_sphere('Well_Core', 0.23, (0, 0, cz), M['core'], C, parent=root, subdiv=3, scale=(1, 1, 1.12))
    add_sphere('Well_CoreHot', 0.12, (0, 0, cz), M['spark'], C, parent=root, subdiv=2)
    for k in range(7):
        a = k * 2.399
        rr = 0.62 + 0.14 * sin(k)
        zz = cz + 0.22 * sin(k * 1.9 + 0.5)
        add_sphere(f'Well_OrbitDot{k}', 0.04 + 0.018 * (k % 3), (cos(a) * rr, sin(a) * rr * 0.78, zz), M['spark'], C, parent=root, subdiv=1)
    # floating droplets rising from the well
    for k in range(10):
        a = k * 1.91 + 0.5
        rr = 0.35 + 0.35 * sin(k * 2.3 + 1)
        zz = 1.05 + 0.07 * k + 0.14 * sin(k * 1.7)
        add_sphere(f'Well_Droplet{k}', 0.036 + 0.018 * (k % 3), (cos(a) * rr, sin(a) * rr, zz), M['core'], C, parent=root,
                   subdiv=1, scale=(1, 1, 1.35))
    # bucket and ladle
    add_cyl('Well_Bucket', 0.17, 0.20, 0.27, (0.78, -0.56, 0.93), M['wood'], C, parent=root, seg=16, bevel=0.02)
    add_torus('Well_BucketBand', 0.195, 0.018, (0.78, -0.56, 0.99), M['brass_dark'], C, parent=root, mseg=24, sseg=8)
    add_curve_tube('Well_BucketHandle', [(0.62, -0.56, 1.05), (0.68, -0.60, 1.24), (0.78, -0.58, 1.30), (0.88, -0.60, 1.24), (0.94, -0.56, 1.05)],
                   0.016, M['brass_dark'], C, parent=root)
    # curved timber bench on the near-left edge
    add_box('Well_BenchSeat', (1.35, 0.36, 0.08), (-1.15, -1.25, 0.48), M['wood_light'], C, parent=root, rot=(0, 0, radians(-38)), bevel=0.035)
    for sx in (-0.45, 0.45):
        bx = -1.15 + sx * cos(radians(-38))
        by = -1.25 + sx * sin(radians(-38))
        add_box(f'Well_BenchLeg{sx}', (0.11, 0.32, 0.46), (bx, by, 0.24), M['wood'], C, parent=root, rot=(0, 0, radians(-38)), bevel=0.03)
    # practical light (intensity is managed by mood)
    _point_light('P_Well', (0, 0, 1.25), (0.35, 0.92, 1.0), 12.0, 0.5, parent=root, coll=C)
    bpy.context.view_layer.update()
    anchors['star_well'] = root.matrix_world @ Vector((0, 0, 2.1))
    return root, anchors


# ---------------------------------------------------------------------------
# Airship and mooring mast
# ---------------------------------------------------------------------------
AIRSHIP_LOC = (8.85, 1.15, 8.0)
AIRSHIP_ROT_Z = radians(11)
AIRSHIP_ROT_Y = radians(-4)
MAST_XY = (6.95, 3.35)
MAST_HEIGHT = 4.9


def build_mast(M, coll):
    C = coll
    x, y = MAST_XY
    z0 = top_height(x, y) - 0.15
    root = add_empty('MooringMast', (x, y, z0), C)
    # lattice pylon: four slim posts rising to a crow's nest
    for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        ox, oy = sx * 0.24, sy * 0.24
        p_bot = Vector((ox * 1.5, oy * 1.5, 0.0))
        p_top = Vector((ox * 0.55, oy * 0.55, MAST_HEIGHT))
        add_rod(f'Mast_Leg{sx}{sy}', p_bot, p_top, 0.055, M['wood'], C, parent=root, r2=0.038)
    for k in range(5):
        t = 0.12 + k * 0.20
        z = MAST_HEIGHT * t
        w = lerp(0.30, 0.16, t)
        for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            a = Vector((sx * w, sy * w, z))
            b = Vector((sx * w, -sy * w, z)) if k % 2 == 0 else Vector((-sx * w, sy * w, z))
            add_rod(f'Mast_Brace{k}{sx}{sy}', a, b, 0.024, M['iron_teal'], C, parent=root)
    add_cyl('Mast_Landing', 0.46, 0.42, 0.12, (0, 0, MAST_HEIGHT - 0.22), M['wood_light'], C, parent=root, seg=18, bevel=0.03)
    add_torus('Mast_Rail', 0.42, 0.028, (0, 0, MAST_HEIGHT + 0.25), M['brass'], C, parent=root, mseg=28, sseg=8)
    for k in range(6):
        a = k * pi / 3
        add_cyl(f'Mast_RailPost{k}', 0.022, 0.022, 0.48, (cos(a) * 0.42, sin(a) * 0.42, MAST_HEIGHT + 0.02), M['brass'], C, parent=root, seg=6)
    add_cyl('Mast_Winch', 0.18, 0.14, 0.24, (0.36, 0.1, 0.58), M['brass_dark'], C, parent=root, seg=14, rot=(pi / 2, 0, 0.2))
    add_sphere('Mast_TopLamp', 0.11, (0, 0, MAST_HEIGHT + 0.42), M['lantern'], C, parent=root, subdiv=2)
    # pennant
    v = [Vector((0, 0, MAST_HEIGHT + 0.85)), Vector((0.95, 0.1, MAST_HEIGHT + 0.70)), Vector((0, 0, MAST_HEIGHT + 0.55))]
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in v]
    bm.faces.new(vs)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.025)
    obj_from_bm('Mast_Pennant', bm, M['orange'], C, parent=root, smooth=False)
    add_rod('Mast_PennantPole', (0, 0, MAST_HEIGHT + 0.2), (0, 0, MAST_HEIGHT + 0.9), 0.022, M['brass'], C, parent=root)
    bpy.context.view_layer.update()
    return root, root.matrix_world @ Vector((0, 0, MAST_HEIGHT + 0.05))


def build_airship(M, coll, mast_top):
    C = coll
    root = add_empty('Airship_Kestrel', AIRSHIP_LOC, C, rot=(0, AIRSHIP_ROT_Y, AIRSHIP_ROT_Z))
    root.scale = (0.94, 0.94, 0.94)
    bpy.context.view_layer.update()
    anchors = {}
    # ---- striped envelope ----------------------------------------------------
    slices, seg = 26, 34
    verts, faces, midx = [], [], []
    mats = [M['cream'], M['roof'], M['brass']]
    for i in range(slices + 1):
        phi = pi * i / slices
        xx = cos(phi)
        rr = sin(phi)
        for j in range(seg):
            a = 2 * pi * j / seg
            verts.append((xx * 2.9, cos(a) * rr * 1.2, sin(a) * rr * 1.2))
    for i in range(slices):
        x_c = 0.5 * (cos(pi * i / slices) + cos(pi * (i + 1) / slices))
        ax = abs(x_c)
        if 0.55 <= ax < 0.62:
            mi = 1
        elif 0.62 <= ax < 0.66:
            mi = 2
        elif 0.82 <= ax < 0.90:
            mi = 1
        elif ax >= 0.955:
            mi = 2
        else:
            mi = 0
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + (j + 1) % seg
            d = (i + 1) * seg + j
            faces.append((a, b, c, d))
            midx.append(mi)
    env = mesh_from_faces('Airship_Envelope', verts, faces, None, C, parent=root, smooth=True, materials=mats,
                          material_indices=midx, sharp_angle=80)
    # nose cone & tail cap
    add_cyl('Airship_NoseCap', 0.22, 0.04, 0.34, (2.98, 0, 0), M['brass'], C, parent=root, seg=18, rot=(0, pi / 2, 0))
    add_sphere('Airship_TailCap', 0.17, (-2.92, 0, 0), M['brass'], C, parent=root, subdiv=2, scale=(0.8, 1, 1))
    # reinforcing hoops
    for hx, hr in [(1.62, 0.96), (-1.72, 0.94)]:
        add_torus(f'Airship_Hoop{hx}', hr, 0.04, (hx, 0, 0), M['brass_dark'], C, parent=root, rot=(0, pi / 2, 0), scale=(1, 1, 1.14), mseg=40, sseg=8)
    # ---- tail fins -----------------------------------------------------------
    fin_poly = [(-2.25, 0.48), (-2.98, 1.10), (-3.30, 1.08), (-3.05, 0.45), (-2.42, 0.12)]
    for k in range(3):
        ang = k * 2 * pi / 3 + radians(30)
        bm = bmesh.new()
        v0 = [bm.verts.new((x, -0.035, z)) for x, z in fin_poly]
        v1 = [bm.verts.new((x, 0.035, z)) for x, z in fin_poly]
        bm.faces.new(list(reversed(v0)))
        bm.faces.new(v1)
        for i in range(len(fin_poly)):
            bm.faces.new((v0[i], v0[(i + 1) % len(fin_poly)], v1[(i + 1) % len(fin_poly)], v1[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        fin = obj_from_bm(f'Airship_Fin{k}', bm, M['roof'], C, parent=root, rot=(ang, 0, 0), smooth=False)
    # ---- gondola -------------------------------------------------------------
    gx, gy, gz = 0.12, 0.0, -1.72
    add_box('Airship_Gondola', (1.55, 0.64, 0.52), (gx, gy, gz), M['wood'], C, parent=root, bevel=0.10, seg=3)
    add_box('Airship_GondolaTrim', (1.64, 0.70, 0.09), (gx, gy, gz + 0.25), M['brass_dark'], C, parent=root, bevel=0.03)
    add_box('Airship_GondolaKeel', (1.1, 0.28, 0.1), (gx, gy, gz - 0.28), M['wood_light'], C, parent=root, bevel=0.03)
    # warm windows on the visible side
    for k in range(4):
        wx = gx - 0.48 + k * 0.33
        add_box(f'Airship_Win{k}', (0.2, 0.035, 0.18), (wx, -0.325, gz + 0.035), M['window'], C, parent=root, bevel=0.015)
        add_box(f'Airship_WinMull{k}', (0.028, 0.03, 0.19), (wx, -0.35, gz + 0.035), M['brass_dark'], C, parent=root, bevel=0.0)
        add_box(f'Airship_WinMullH{k}', (0.2, 0.03, 0.028), (wx, -0.35, gz + 0.035), M['brass_dark'], C, parent=root, bevel=0.0)
    add_box('Airship_WinBack0', (0.22, 0.035, 0.18), (gx - 0.3, 0.325, gz + 0.035), M['window'], C, parent=root, bevel=0.015)
    add_box('Airship_WinBack1', (0.22, 0.035, 0.18), (gx + 0.25, 0.325, gz + 0.035), M['window'], C, parent=root, bevel=0.015)
    # canopy roof over gondola
    add_box('Airship_GondolaRoof', (1.42, 0.58, 0.07), (gx, gy, gz + 0.33), M['roof'], C, parent=root, bevel=0.04, seg=3)
    # suspension cables
    for sx in (-0.58, 0.62):
        for sy in (-0.20, 0.20):
            top_pt = Vector((gx + sx, sy * 1.4, -0.92 + 0.12 * abs(sx)))
            bot_pt = Vector((gx + sx * 0.78, sy, gz + 0.33))
            add_rod(f'Airship_Cable{sx}{sy}', top_pt, bot_pt, 0.018, M['iron'], C, parent=root, seg=6)
    # bowsprit and twin propellers
    add_rod('Airship_Bowsprit', (gx + 0.78, 0, gz + 0.1), (gx + 1.45, 0, gz + 0.32), 0.035, M['brass'], C, parent=root)
    for sgn in (-1, 1):
        add_rod(f'Airship_PropArm{sgn}', (gx - 0.32, sgn * 0.32, gz + 0.02), (gx - 0.32, sgn * 0.72, gz + 0.02), 0.04, M['brass_dark'], C, parent=root)
        hub = Vector((gx - 0.32, sgn * 0.76, gz + 0.02))
        add_sphere(f'Airship_PropHub{sgn}', 0.075, hub, M['brass'], C, parent=root, subdiv=2, scale=(1, 0.7, 1))
        for b in range(2):
            a = b * pi / 2 + 0.55 * sgn
            add_sphere(f'Airship_PropBlade{sgn}{b}', 0.22, hub, M['wood_light'], C, parent=root, subdiv=2,
                       scale=(0.38, 0.05, 0.075), rot=(a, 0, 0))
    # mooring line from gondola belly to mast top
    belly_world = root.matrix_basis @ Vector((gx, 0, gz - 0.28))
    mid = (belly_world + Vector(mast_top)) * 0.5 + Vector((0.25, -0.1, -0.55))
    rope_pts = [belly_world, belly_world.lerp(mid, 0.55) + Vector((0, 0, -0.25)), mid, Vector(mast_top) + Vector((0.05, 0.03, 0.15)), Vector(mast_top)]
    add_curve_tube('Airship_MooringRope', rope_pts, 0.026, M['wood'], C)
    # a small red flag at the tail
    add_rod('Airship_TailPole', (-3.15, 0, 1.02), (-3.15, 0, 1.42), 0.02, M['brass'], C, parent=root)
    add_box('Airship_TailFlag', (0.32, 0.025, 0.18), (-3.32, 0, 1.34), M['orange'], C, parent=root, bevel=0.03)
    bpy.context.view_layer.update()
    anchors['airship'] = root.matrix_world @ Vector((0.4, 0, 0.2))
    anchors['airship_gondola'] = root.matrix_world @ Vector((gx, 0, gz))
    return root, anchors


def build_floating_islet(name, loc, scale, seed, spec, M, coll):
    """Small satellite island (rock body, grass cap, tree/bush and vines)."""
    root = add_empty(name, loc, coll, rot=(radians(3 * sin(seed)), radians(4 * cos(seed * 1.3)), radians(25 * seed % 360)))
    root.scale = (scale, scale, scale)
    # rock body
    bm = bm_ico(1.0, 3)
    for v in bm.verts:
        p = v.co.normalized()
        n = fbm(p.x * 1.9 + seed * 2.1, p.y * 1.9 - seed, p.z * 1.9 + seed * 0.7, 4, seed * 0.3)
        n2 = fbm(p.x * 4.2 - seed, p.y * 4.2, p.z * 4.2, 3, seed)
        s = 1.0 + n * 0.42 + n2 * 0.18
        # elongate downward, flatten top
        zz = p.z if p.z > 0 else p.z * (1.55 + 0.25 * n * 2)
        if p.z > 0.35:
            zz = 0.35 + (p.z - 0.35) * 0.25
        v.co = Vector((p.x * s, p.y * s * 0.9, zz * s))
    obj_from_bm(name + '_Rock', bm, M['rock'], coll, parent=root, loc=(0, 0, -0.55), smooth=True)
    # earth rim and grass cap
    for nm, zc, zs, mat, rr in [('Earth', -0.10, 0.26, M['soil'], 1.04), ('Grass', 0.0, 0.22, M['grass'], 1.0)]:
        bm = bm_ico(1.0, 3)
        for v in bm.verts:
            p = v.co.normalized()
            n = fbm(p.x * 2.0 + seed, p.y * 2.0 - seed, 0.3, 3, seed)
            s = 1.0 + n * 0.33
            v.co = Vector((p.x * s * rr, p.y * s * 0.9 * rr, p.z * zs * s + (0.04 * n if p.z > 0 else 0)))
        obj_from_bm(f'{name}_{nm}', bm, mat, coll, parent=root, loc=(0, 0, zc), smooth=True)
    # vegetation
    if spec.get('tree') == 'round':
        P.make_tree(name + '_Tree', (0.02, 0.0, 0.02), height=spec.get('height', 2.1), radius=spec.get('radius', 0.95),
                    seed=seed * 7.1, mats=spec['mats'], coll=coll, parent=root, trunk_radius=0.11, subdiv=2, blobs=5,
                    tufts=3, lean=(0.1 * sin(seed), 0.08 * cos(seed)))
    elif spec.get('tree') == 'pine':
        P.make_pine(name + '_Pine', (0.0, 0.0, 0.0), spec.get('height', 2.5), spec.get('radius', 0.78), seed * 3.1,
                    M['leaf_pine'], coll, M['bark'], parent=root, tiers=5)
    elif spec.get('tree') == 'bush':
        P.make_bush(name + '_Bush', (0, 0, 0.04), spec.get('radius', 0.45), seed * 2.3, [M['leaf_bush'], M['leaf_mid']], coll, parent=root)
    if spec.get('flowers', True):
        for k in range(5):
            a = k * 1.7 + seed
            P.make_flower((cos(a) * 0.62, sin(a) * 0.52, 0.22), [M['flower_white'], M['flower_pink'], M['flower_yellow']][k % 3], coll,
                          seed + k, scale=1.3, parent=root)
    # hanging vines
    for k in range(4):
        a = k * 1.6 + seed * 1.1
        p0 = Vector((cos(a) * 0.82, sin(a) * 0.72, -0.12))
        p1 = Vector((cos(a) * 0.95, sin(a) * 0.84, -0.75 - 0.2 * sin(seed + k)))
        p2 = Vector((cos(a) * 0.88 + 0.09 * sin(k + seed), sin(a) * 0.80, -1.45 - 0.3 * cos(seed + k)))
        add_curve_tube(f'{name}_Vine{k}', [p0, p1, p2], 0.028, M['leaf_deep'], coll, parent=root)
    bpy.context.view_layer.update()
    return root, root.matrix_world.translation.copy()

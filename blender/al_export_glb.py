"""Export a web-friendly GLB of the Aerolith scene for the Three.js viewer.

Run:  blender -b blender/aerolith.blend -P blender/al_export_glb.py -- <out.glb>

The Cycles scene relies on procedural shaders that glTF cannot carry, so this
script flattens every material to a single representative colour (keeping
emissive materials emissive so Three.js can drive them live), drops camera-only
sky dressing (stars, fireflies, sun/moon discs, meteors, birds) and decimates
the cloud sea. All terrain, landmarks, trees, water, airship and cloud geometry
is the same mesh that was modelled and rendered in Blender.
"""
import sys
import os
import bpy

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(argv[0] if argv else 'site/assets/models/aerolith.glb')

# Representative flat colours for the procedural Cycles materials.
PROC_COLORS = {
    'Rock_Cliff': ('#4C5B56', 0.92, None, 0.0),
    'Earth_Edge': ('#5A4030', 0.93, None, 0.0),
    'Grass_Meadow': ('#588545', 0.93, None, 0.0),
    'Stone_Path': ('#B9AD93', 0.86, None, 0.0),
    'Plaster_Warm': ('#EBD9B8', 0.84, None, 0.0),
    'Roof_Patina': ('#24545C', 0.62, None, 0.0),
    'Wood_Dark': ('#4B3121', 0.78, None, 0.0),
    'Wood_Light': ('#A88358', 0.8, None, 0.0),
    'Water_Stream': ('#2E8794', 0.12, '#3DB8C0', 0.35),
    'Water_Well': ('#38C6CC', 0.1, '#52E1E4', 1.2),
    'Waterfall': ('#A8ECF0', 0.3, '#BFF6F7', 0.9),
    'Leaf_Deep': ('#24573D', 0.78, None, 0.0),
    'Leaf_Mid': ('#3F7A48', 0.78, None, 0.0),
    'Leaf_Sun': ('#6E9647', 0.78, None, 0.0),
    'Leaf_Olive': ('#66813E', 0.78, None, 0.0),
    'Leaf_Blossom': ('#EEA7AD', 0.78, None, 0.0),
    'Leaf_Pine': ('#28574A', 0.8, None, 0.0),
    'Leaf_Bush': ('#4A7A43', 0.8, None, 0.0),
    'Bark': ('#4A3728', 0.9, None, 0.0),
    'Cloud': ('#F3EDE6', 1.0, '#FFE7D6', 0.12),
    'Cloud_Soft': ('#F6EFE8', 1.0, '#FFE7D6', 0.12),
    'Moon': ('#DCE8F2', 0.8, '#CFE0F4', 2.0),
}
DROP_COLLECTIONS = ('Sky', 'Stars', 'Fireflies')
CLOUD_DECIMATE = 0.13


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    h = h.lstrip('#')
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def rebuild_material(mat, base, rough, emit, emit_strength, alpha=1.0):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    bsdf.inputs['Base Color'].default_value = (*base, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = 0.0
    if emit is not None and emit_strength > 0:
        bsdf.inputs['Emission Color'].default_value = (*emit, 1.0)
        bsdf.inputs['Emission Strength'].default_value = emit_strength
    else:
        bsdf.inputs['Emission Strength'].default_value = 0.0
    bsdf.inputs['Alpha'].default_value = alpha
    if alpha < 1.0:
        mat.surface_render_method = 'BLENDED'
    mat.diffuse_color = (*base, alpha)


def main():
    # 1. drop camera-only sky dressing -------------------------------------
    for cname in DROP_COLLECTIONS:
        coll = bpy.data.collections.get(cname)
        if coll is None:
            continue
        for ob in list(coll.objects):
            bpy.data.objects.remove(ob, do_unlink=True)

    # 2. cloud sea: decimate so it stays light in the browser --------------
    add_clouds = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        if any(c.name == 'Clouds' for c in ob.users_collection):
            mod = ob.modifiers.new('WebDecimate', 'DECIMATE')
            mod.ratio = CLOUD_DECIMATE
            add_clouds.append(ob)

    # 3. flatten materials --------------------------------------------------
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.node_tree is None:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        if mat.name in PROC_COLORS:
            hx, rough, emit_hx, emit_s = PROC_COLORS[mat.name]
            rebuild_material(mat, hex_lin(hx), rough, hex_lin(emit_hx) if emit_hx else None, emit_s)
            continue
        bc = bsdf.inputs['Base Color'].default_value
        base = (bc[0], bc[1], bc[2])
        rough = bsdf.inputs['Roughness'].default_value
        metal = bsdf.inputs['Metallic'].default_value
        emit = bsdf.inputs['Emission Color'].default_value
        es = bsdf.inputs['Emission Strength'].default_value
        alpha = bsdf.inputs['Alpha'].default_value
        rebuild_material(mat, base, rough, (emit[0], emit[1], emit[2]) if es > 0 else None, es, alpha)
        bsdf = mat.node_tree.nodes.get('Principled BSDF') or next(
            n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Metallic'].default_value = metal
        if mat.name == 'Glass_Lantern':
            rebuild_material(mat, base, 0.1, None, 0.0, alpha=0.32)

    # 4. stats ---------------------------------------------------------------
    tris = 0
    meshes = 0
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            meshes += 1
            tris += sum(max(0, len(p.vertices) - 2) for p in ob.data.polygons)
    print(f'EXPORT_PREP meshes={meshes} src_tris={tris} clouds={len(add_clouds)}')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.export_scene.gltf(
        filepath=OUT,
        export_format='GLB',
        use_selection=False,
        export_apply=True,
        export_cameras=False,
        export_lights=False,
        export_extras=True,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_yup=True,
        export_texcoords=False,
        export_normals=True,
        export_materials='EXPORT',
    )
    print(f'EXPORT_DONE {OUT} {os.path.getsize(OUT) / 1e6:.2f} MB')


main()

"""Aerolith — the three weathers the island can be asked for.

Each mood updates the sky, lights, cloud tint and emissive materials without rebuilding geometry.
"""
import math
from math import radians
from mathutils import Vector

MOOD_ORDER = ['first-light', 'amber-hour', 'starfall']

MOODS = {
    'first-light': {
        'label': 'First light',
        'sky': [(0.0, '#FFE3C4'), (0.085, '#F2E3D4'), (0.19, '#B8D4DD'), (0.32, '#6AA4C6'), (0.62, '#24628F')],
        'glow_color': '#FFD2A6', 'glow_power': 6.0, 'glow_gain': 0.62, 'sun_dir': (0.62, 0.72, 0.16),
        'world_strength': 0.72, 'exposure': 0.18, 'look': 'AgX - Medium High Contrast',
        'key': {'dir': (14, -3.0, 7.0), 'color': '#FFD4A6', 'energy': 7.2, 'angle': 2.6},
        'rim': {'dir': (-12, 9, 8), 'color': '#8FCBE6', 'energy': 2.8, 'angle': 4.0},
        'fill_energy': 22.0, 'fill_color': '#BCDCE8',
        'cloud': '#F3EBE4', 'cloud_emit': '#FFD9C4', 'cloud_emit_strength': 0.04,
        'cloud_soft': '#F5EEE8', 'cloud_soft_emit': 0.06,
        'window': 2.6, 'lamp': 14.0, 'lantern': 5.5, 'spark': 13.0, 'core': 3.2, 'crystal': 1.3,
        'water_well': 0.9, 'waterfall': 0.8, 'water_emit': 0.2,
        'sun_visible': True, 'sun_color': '#FFE0BE', 'sun_energy': 10.0,
        'moon_visible': False, 'stars_visible': False, 'fireflies_visible': False,
        'house_lamp': 30.0, 'house_door': 9.0, 'cottage_door': 8.0, 'well_light': 4.0, 'crystal_light': 2.0, 'orchard_light': 0.0,
        'bloom': {'threshold': 0.82, 'radius': 26, 'strength': 0.28},
        'grade': {'contrast': 1.025, 'saturation': 1.07, 'vignette': 0.16, 'fade': 0.0},
    },
    'amber-hour': {
        'label': 'Amber hour',
        'sky': [(0.0, '#FFC680'), (0.085, '#F8AC7E'), (0.19, '#D58F92'), (0.32, '#6E93B4'), (0.62, '#1F4E75')],
        'glow_color': '#FFAE5C', 'glow_power': 5.0, 'glow_gain': 0.85, 'sun_dir': (0.62, 0.72, 0.16),
        'world_strength': 0.60, 'exposure': 0.14, 'look': 'AgX - Medium High Contrast',
        'key': {'dir': (13, 5.0, 5.2), 'color': '#FFA452', 'energy': 7.6, 'angle': 2.4},
        'rim': {'dir': (-10, 12, 7), 'color': '#6F9FCE', 'energy': 2.6, 'angle': 4.0},
        'fill_energy': 34.0, 'fill_color': '#9BB9D8',
        'cloud': '#EFD3C2', 'cloud_emit': '#FFB37D', 'cloud_emit_strength': 0.035,
        'cloud_soft': '#F1D8C8', 'cloud_soft_emit': 0.06,
        'window': 3.6, 'lamp': 20.0, 'lantern': 8.0, 'spark': 16.0, 'core': 4.0, 'crystal': 1.8,
        'water_well': 1.1, 'waterfall': 0.9, 'water_emit': 0.24,
        'sun_visible': True, 'sun_color': '#FFB266', 'sun_energy': 18.0,
        'moon_visible': False, 'stars_visible': False, 'fireflies_visible': False,
        'house_lamp': 60.0, 'house_door': 16.0, 'cottage_door': 14.0, 'well_light': 7.0, 'crystal_light': 4.0, 'orchard_light': 14.0,
        'bloom': {'threshold': 0.80, 'radius': 30, 'strength': 0.38},
        'grade': {'contrast': 1.04, 'saturation': 1.10, 'vignette': 0.18, 'fade': 0.0},
    },
    'starfall': {
        'label': 'Starfall',
        'sky': [(0.0, '#7C89B0'), (0.085, '#4C6490'), (0.19, '#27436D'), (0.32, '#11284F'), (0.62, '#040C22')],
        'glow_color': '#5E7BB4', 'glow_power': 3.2, 'glow_gain': 0.50, 'sun_dir': (-0.35, 0.80, 0.22),
        'world_strength': 0.28, 'exposure': 0.55, 'look': 'AgX - Medium High Contrast',
        'key': {'dir': (8, -10, 16), 'color': '#9FC2FF', 'energy': 1.5, 'angle': 3.0},
        'rim': {'dir': (-12, 11, 8), 'color': '#49B6D0', 'energy': 2.2, 'angle': 3.0},
        'fill_energy': 10.0, 'fill_color': '#5F82C8',
        'cloud': '#4C5D8A', 'cloud_emit': '#36467A', 'cloud_emit_strength': 0.05,
        'cloud_soft': '#65749E', 'cloud_soft_emit': 0.08,
        'window': 9.0, 'lamp': 34.0, 'lantern': 18.0, 'spark': 26.0, 'core': 12.0, 'crystal': 9.0,
        'water_well': 4.5, 'waterfall': 2.6, 'water_emit': 0.35,
        'sun_visible': False, 'sun_color': '#FFD8B2', 'sun_energy': 0.0,
        'moon_visible': True, 'stars_visible': True, 'fireflies_visible': True,
        'house_lamp': 520.0, 'house_door': 60.0, 'cottage_door': 55.0, 'well_light': 70.0, 'crystal_light': 55.0, 'orchard_light': 150.0,
        'bloom': {'threshold': 0.72, 'radius': 34, 'strength': 0.62},
        'grade': {'contrast': 1.045, 'saturation': 1.12, 'vignette': 0.28, 'fade': 0.0},
    },
}


def _rgba(hexstr):
    from al_common import rgba
    return rgba(hexstr)


def _set_bsdf_emission(mat, color_hex=None, strength=None):
    if mat is None or not mat.use_nodes:
        return
    b = mat.node_tree.nodes.get('Principled BSDF')
    if b is None:
        return
    if color_hex is not None:
        b.inputs['Emission Color'].default_value = _rgba(color_hex)
    if strength is not None:
        b.inputs['Emission Strength'].default_value = strength


def _set_base(mat, color_hex):
    b = mat.node_tree.nodes.get('Principled BSDF')
    if b is not None:
        b.inputs['Base Color'].default_value = _rgba(color_hex)


def apply_mood(mood_key, M=None, sky_from=None):
    """Apply a named weather preset to the current scene. sky_from overrides the sky gradient height range."""
    import bpy
    scene = bpy.context.scene
    cfg = MOODS[mood_key]
    if M is None:
        M = {m.name: m for m in bpy.data.materials}
    mats = {k: bpy.data.materials.get(v.name if hasattr(v, 'name') else str(v)) for k, v in {
        'window': 'Window_Glow', 'lamp': 'Lantern_Core', 'lantern': 'Lantern_String', 'spark': 'Spark',
        'core': 'Star_Core', 'crystal': 'Crystal_Glow', 'water_well': 'Water_Well', 'waterfall': 'Waterfall',
        'water': 'Water_Stream', 'cloud': 'Cloud', 'cloud_soft': 'Cloud_Soft', 'sun': 'SunDisc', 'moon': 'Moon',
        'star': 'Star', 'firefly': 'Firefly',
    }.items()}

    # ---- world --------------------------------------------------------------
    world = scene.world
    nt = world.node_tree
    ramp = nt.nodes.get('SkyRamp')
    if ramp is not None:
        for i, (pos, col) in enumerate(cfg['sky']):
            if i < len(ramp.color_ramp.elements):
                el = ramp.color_ramp.elements[i]
                el.position = pos
                el.color = _rgba(col)
    height = nt.nodes.get('SkyHeight')
    if height is not None and sky_from is not None:
        height.inputs['From Min'].default_value = sky_from[0]
        height.inputs['From Max'].default_value = sky_from[1]
    glow = nt.nodes.get('SkyGlow')
    if glow is not None:
        glow.inputs['Color2'].default_value = _rgba(cfg['glow_color'])
    sv = nt.nodes.get('SunVec')
    if sv is not None:
        sd = Vector(cfg['sun_dir']).normalized()
        for i in range(3):
            sv.inputs[i].default_value = sd[i]
    gp = nt.nodes.get('GlowPower')
    if gp is not None:
        gp.inputs[1].default_value = cfg['glow_power']
    gg = nt.nodes.get('GlowGain')
    if gg is not None:
        gg.inputs[1].default_value = cfg['glow_gain']
    bg = nt.nodes.get('WorldBG')
    if bg is not None:
        bg.inputs['Strength'].default_value = cfg['world_strength']

    # ---- lamps --------------------------------------------------------------
    for name, key in [('Key_Sun', 'key'), ('Rim_Sun', 'rim')]:
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        k = cfg[key]
        d = Vector(k['dir']).normalized()
        ob.location = d * 25.0
        ob.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        ld = ob.data
        ld.color = _rgba(k['color'])[:3]
        ld.energy = k['energy']
        ld.angle = radians(k['angle'])
    fill = bpy.data.objects.get('Fill_Area')
    if fill is not None:
        fill.data.color = _rgba(cfg['fill_color'])[:3]
        fill.data.energy = cfg['fill_energy']

    practical = {
        'P_HouseLamp': cfg['house_lamp'], 'P_HouseDoor': cfg['house_door'], 'P_CottageDoor': cfg['cottage_door'],
        'P_Well': cfg['well_light'], 'P_Crystal': cfg['crystal_light'], 'P_Orchard': cfg.get('orchard_light', 0.0),
        'P_Deck': cfg.get('deck_light', 0.0),
    }
    for name, energy in practical.items():
        ob = bpy.data.objects.get(name)
        if ob is not None:
            ob.data.energy = energy
    # extra warm fill in starfall for the stair lamps
    deck = bpy.data.objects.get('P_Deck')
    if deck is not None:
        deck.data.energy = 35.0 if mood_key == 'starfall' else 0.0

    # ---- emissive and tinted materials --------------------------------------
    _set_bsdf_emission(mats['window'], strength=cfg['window'])
    _set_bsdf_emission(mats['lamp'], strength=cfg['lamp'])
    _set_bsdf_emission(mats['lantern'], strength=cfg['lantern'])
    _set_bsdf_emission(mats['spark'], strength=cfg['spark'])
    _set_bsdf_emission(mats['core'], strength=cfg['core'])
    _set_bsdf_emission(mats['crystal'], strength=cfg['crystal'])
    _set_bsdf_emission(mats['water_well'], strength=cfg['water_well'])
    _set_bsdf_emission(mats['water'], strength=cfg['water_emit'])
    _set_bsdf_emission(mats['firefly'], strength=22.0 if cfg['fireflies_visible'] else 0.0)
    # waterfall: both Base Color and Emission Color are fed by the ramp; raise emission strength only
    _set_bsdf_emission(mats['waterfall'], strength=cfg['waterfall'])
    # clouds
    _set_base(mats['cloud'], cfg['cloud'])
    _set_bsdf_emission(mats['cloud'], color_hex=cfg['cloud_emit'], strength=cfg['cloud_emit_strength'])
    _set_base(mats['cloud_soft'], cfg['cloud_soft'])
    _set_bsdf_emission(mats['cloud_soft'], color_hex=cfg['cloud_emit'], strength=cfg['cloud_soft_emit'])
    # sun disc
    if mats['sun'] is not None:
        _set_bsdf_emission(mats['sun'], color_hex=cfg['sun_color'], strength=cfg['sun_energy'])
        _set_base(mats['sun'], cfg['sun_color'])
    ob = bpy.data.objects.get('SunDisc')
    if ob is not None:
        ob.hide_render = not cfg['sun_visible']
    ob = bpy.data.objects.get('Moon')
    if ob is not None:
        ob.hide_render = not cfg['moon_visible']
    stars = bpy.data.collections.get('Stars')
    if stars is not None:
        stars.hide_render = not cfg['stars_visible']
    ff = bpy.data.collections.get('Fireflies')
    if ff is not None:
        ff.hide_render = not cfg['fireflies_visible']
    # cloud mist/spray should follow the weather too — handled by cloud_soft material
    # colour management
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = cfg['look']
    scene.view_settings.exposure = cfg['exposure']
    scene['weather'] = mood_key
    return cfg


def setup_cycles(scene, samples=128, use_gpu=True):
    import bpy
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02 if samples < 200 else 0.01
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPTIX' if use_gpu else 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 0
    if use_gpu:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        try:
            prefs.compute_device_type = 'OPTIX'
            prefs.get_devices()
            for dev in prefs.devices:
                dev.use = (dev.type in ('OPTIX', 'CUDA'))
            scene.cycles.device = 'GPU'
        except Exception as e:
            print('GPU setup failed, using CPU:', e)
            scene.cycles.device = 'CPU'
    else:
        scene.cycles.device = 'CPU'

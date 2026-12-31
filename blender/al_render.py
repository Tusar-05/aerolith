"""Aerolith — apply weathers and render cameras from the saved blend.

Run:
    blender -b blender/aerolith.blend -P blender/al_render.py -- --preset final
    blender -b blender/aerolith.blend -P blender/al_render.py -- --jobs "hero_desktop:amber-hour:960:24"

Job syntax: camera:mood:width:samples[:outdir]
"""
import os
import sys
import json
import time
from math import sin, cos, pi, radians
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy
import al_moods
from al_moods import apply_mood, setup_cycles, MOODS, MOOD_ORDER
from al_common import screen_ray

ROOT_DIR = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT_DIR, 'renders', 'raw')

# ---------------------------------------------------------------------------
# Shot tables
# ---------------------------------------------------------------------------
# camera -> {mood: {width, samples, sun:(u,v) or None, moon:(u,v) or None, extra overrides}}
HERO_MOODS = ['first-light', 'amber-hour', 'starfall']

SKY_POS = {
    'hero_desktop': {
        'sun': {m: (0.87, 0.855) for m in ['first-light', 'amber-hour']},
        'moon': {'starfall': (0.66, 0.835)},
        'sky_from': (-0.05, 0.215),
    },
    'hero_mobile': {
        'sun': {m: (0.84, 0.72) for m in ['first-light', 'amber-hour']},
        'moon': {'starfall': (0.77, 0.785)},
        'sky_from': (-0.04, 0.36),
    },
    'detail_lantern': {'moon': {'starfall': (0.20, 0.16)}},
    'detail_orchard': {'moon': {'starfall': (0.92, 0.08)}},
    'detail_stairs': {'sun': {'amber-hour': (0.88, 0.42), 'first-light': (0.88, 0.30)},
                      'moon': {'starfall': (0.86, 0.16)}},
    'detail_well': {'moon': {'starfall': (0.82, 0.12)}},
    'note_airship': {'sun': {'first-light': (0.88, 0.28), 'amber-hour': (0.88, 0.30)},
                     'moon': {'starfall': (0.86, 0.2)}},
    'note_waterfall': {},
    'note_bridge': {},
}

# field-note / detail preferred weathers
CAMERA_MOOD = {
    'detail_lantern': 'starfall',
    'detail_orchard': 'starfall',
    'detail_stairs': 'first-light',
    'detail_well': 'starfall',
    'note_airship': 'first-light',
    'note_waterfall': 'first-light',
    'note_bridge': 'amber-hour',
}


def build_preset(name, quality='final'):
    jobs = []
    if name in ('final', 'final_hero', 'hero_preview'):
        for m in HERO_MOODS:
            if quality == 'final':
                jobs.append(('hero_desktop', m, 2400, 160))
                jobs.append(('hero_mobile', m, 1080, 160))
            else:
                jobs.append(('hero_desktop', m, 960, 24))
                jobs.append(('hero_mobile', m, 600, 24))
    if name in ('final', 'final_rest', 'rest_preview'):
        table = [('detail_lantern', 1100, 144), ('detail_orchard', 1100, 144), ('detail_stairs', 1100, 144),
                 ('detail_well', 1100, 144), ('note_airship', 1280, 144), ('note_waterfall', 1280, 144),
                 ('note_bridge', 1280, 144)]
        for cam, w, s in table:
            if quality == 'final':
                jobs.append((cam, CAMERA_MOOD[cam], w, s))
            else:
                jobs.append((cam, CAMERA_MOOD[cam], 620, 24))
    if name == 'all_preview':
        jobs = build_preset('hero_preview', 'preview') + build_preset('rest_preview', 'preview')
    if name == 'desktop_preview':
        for m in HERO_MOODS:
            jobs.append(('hero_desktop', m, 1100, 28))
        jobs.append(('hero_mobile', 'amber-hour', 540, 24))
    return jobs


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def set_resolution(scene, cam, width):
    aw, ah = cam['aspect_w'], cam['aspect_h']
    aspect = aw / ah
    h = int(round(width / aspect / 2.0)) * 2
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    bpy.context.view_layer.update()


def place_props(cam_name, cam, mood, cfg):
    sky = SKY_POS.get(cam_name, {})
    sun = bpy.data.objects.get('SunDisc')
    moon = bpy.data.objects.get('Moon')
    if sun is not None:
        uv = sky.get('sun', {}).get(mood)
        if uv is not None and cfg['sun_visible']:
            sun.location = screen_ray(cam, uv[0], uv[1], 150.0)
    if moon is not None:
        uv = sky.get('moon', {}).get(mood, None)
        if uv is None and cfg['moon_visible'] and cam_name.startswith('hero'):
            uv = (0.80, 0.80)
        if uv is not None and cfg['moon_visible']:
            moon.location = screen_ray(cam, uv[0], uv[1], 120.0)
            # orient its subtle baked shading toward camera (flat disc look)
            d = moon.location - cam.location
            moon.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()


def render_job(scene, cam_name, mood, width, samples, outdir, prefix=''):
    cam = bpy.data.objects.get(cam_name if cam_name.startswith('CAM_') else {
        'hero_desktop': 'CAM_Hero_Desktop', 'hero_mobile': 'CAM_Hero_Mobile',
        'detail_lantern': 'CAM_Detail_Lantern', 'detail_orchard': 'CAM_Detail_Orchard',
        'detail_stairs': 'CAM_Detail_Stairs', 'detail_well': 'CAM_Detail_Well',
        'note_airship': 'CAM_Note_Airship', 'note_waterfall': 'CAM_Note_Waterfall',
        'note_bridge': 'CAM_Note_Bridge',
    }[cam_name])
    scene.camera = cam
    set_resolution(scene, cam, width)
    sky_from = SKY_POS.get(cam_name, {}).get('sky_from')
    cfg = apply_mood(mood, None, sky_from=sky_from)
    place_props(cam_name, cam, mood, cfg)
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02 if samples <= 48 else 0.012
    scene.cycles.use_denoising = True
    # film & output
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 20
    os.makedirs(outdir, exist_ok=True)
    fname = f'{prefix}{cam_name}__{mood}.png'
    scene.render.filepath = os.path.join(outdir, fname)
    t0 = time.time()
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    print(f'RENDERED {fname} in {time.time() - t0:.1f}s  ({scene.render.resolution_x}x{scene.render.resolution_y}, {samples} spp)')
    return scene.render.filepath


def parse_args():
    argv = sys.argv
    args = argv[argv.index('--') + 1:] if '--' in argv else []
    out = {'preset': None, 'jobs': [], 'outdir': RAW_DIR, 'prefix': '', 'samples': None}
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--preset':
            out['preset'] = args[i + 1]; i += 2
        elif a == '--jobs':
            for part in args[i + 1].split(','):
                p = part.strip().split(':')
                cam, mood, w, s = p[0], p[1], int(p[2]), int(p[3])
                od = p[4] if len(p) > 4 else out['outdir']
                out['jobs'].append((cam, mood, w, s, od))
            i += 2
        elif a == '--outdir':
            out['outdir'] = args[i + 1]; i += 2
        elif a == '--prefix':
            out['prefix'] = args[i + 1]; i += 2
        elif a == '--samples':
            out['samples'] = int(args[i + 1]); i += 2
        else:
            i += 1
    return out


def main():
    a = parse_args()
    scene = bpy.context.scene
    setup_cycles(scene, 128, use_gpu=True)
    # color management for saving
    scene.render.use_persistent_data = False
    scene.render.threads_mode = 'AUTO'
    jobs = []
    if a['preset']:
        q = 'final' if a['preset'].startswith('final') else 'preview'
        for cam, mood, w, s in build_preset(a['preset'], q):
            jobs.append((cam, mood, w, s, a['outdir']))
    jobs += [(c, m, w, s, od) for (c, m, w, s, od) in a['jobs']]
    print('JOBS', len(jobs))
    os.makedirs(a['outdir'], exist_ok=True)
    for cam, mood, w, s, od in jobs:
        if a['samples']:
            s = a['samples']
        render_job(scene, cam, mood, w, s, od, a['prefix'])
    print('ALL_DONE')


if __name__ == '__main__':
    main()

/* Aerolith — live WebGL scene (Three.js r170)
 * Loads the simplified GLB exported from the Blender scene and drives
 * sky, lights and emissive materials live for three weather moods.
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const MODEL_URL = 'assets/models/aerolith.glb';
const MODEL_WIDTH_UNITS = 25.2; // island + airship, used for portrait framing

const $ = (sel) => document.querySelector(sel);
const body = document.body;
const canvas = $('#stage');
const loaderEl = $('#loader');
const loaderBar = $('#loaderBar');
const loaderPct = $('#loaderPct');
const fallbackEl = $('#fallback');
const moodLine = $('#moodLine');
const hotspotsEl = $('#hotspots');
const placeCard = $('#placeCard');
const placeIndex = $('#placeIndex');
const placeName = $('#placeName');
const placeBlurb = $('#placeBlurb');
const placeBack = $('#placeBack');
const driftToggle = $('#driftToggle');
const resetBtn = $('#resetView');
const dialBtns = [...document.querySelectorAll('.dial__btn')];

const reduceQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
let reduceMotion = reduceQuery.matches;
reduceQuery.addEventListener('change', (e) => {
  reduceMotion = e.matches;
  if (reduceMotion) { drift = false; syncDriftButton(); }
  syncAutoRotate();
});

/* ------------------------------------------------------------------ moods */

const MOODS = {
  'first-light': {
    line: '05:48 · mist sitting on the Long Stair · 4 °C at the ridge',
    sky: { horizon: '#FFE2C6', mid: '#B4D3DF', zenith: '#2C6C99', haze: '#C7D6D8', sunDir: [0.80, 0.16, -0.58], glowColor: '#FFD9A8', glow: 0.85, disc: 1.6 },
    fog: { color: '#C6D8DC', near: 85, far: 330 },
    hemi: { sky: '#D8ECF5', ground: '#7C8B76', intensity: 1.05 },
    key: { color: '#FFD6AC', intensity: 3.0, dir: [0.82, 0.44, 0.3] },
    rim: { color: '#8FCBE6', intensity: 1.0, dir: [-0.72, 0.48, -0.5] },
    exposure: 1.06, envIntensity: 0.6,
    emissive: { window: 0.5, lamp: 0.32, lantern: 0.38, crystal: 0.5, well: 0.35, waterfall: 0.65, spark: 0.3, star: 0.25 },
    points: { house: 6, orchard: 0, well: 2, deck: 0 },
    clouds: { color: '#FFE7D6', intensity: 0.12 },
    stars: 0, fireflies: 0.14,
  },
  'amber-hour': {
    line: '19:26 · brass catching the last sun · 11 °C on the terrace',
    sky: { horizon: '#FFC680', mid: '#CC8C93', zenith: '#17436A', haze: '#DDA18C', sunDir: [0.80, 0.13, -0.58], glowColor: '#FFAE5C', glow: 1.1, disc: 2.2 },
    fog: { color: '#DFA391', near: 85, far: 330 },
    hemi: { sky: '#FFC9A0', ground: '#5C4A40', intensity: 0.62 },
    key: { color: '#FFA452', intensity: 3.7, dir: [0.86, 0.34, -0.3] },
    rim: { color: '#6F9FCE', intensity: 0.95, dir: [-0.62, 0.45, 0.55] },
    exposure: 1.02, envIntensity: 0.52,
    emissive: { window: 1.15, lamp: 0.95, lantern: 1.05, crystal: 1.05, well: 0.8, waterfall: 0.72, spark: 0.65, star: 0.4 },
    points: { house: 14, orchard: 10, well: 5, deck: 8 },
    clouds: { color: '#FFD9C2', intensity: 0.14 },
    stars: 0.04, fireflies: 0.5,
  },
  'starfall': {
    line: '23:10 · lanterns, crystals and a patient moon · −1 °C in the orchard',
    sky: { horizon: '#7C89B0', mid: '#2A4670', zenith: '#040C22', haze: '#1B2B4E', sunDir: [-0.5, 0.5, -0.7], glowColor: '#CFE0FF', glow: 0.75, disc: 2.4 },
    fog: { color: '#14243F', near: 85, far: 330 },
    hemi: { sky: '#627CBC', ground: '#1B2A3A', intensity: 0.5 },
    key: { color: '#A4BCFF', intensity: 1.0, dir: [-0.5, 0.62, 0.6] },
    rim: { color: '#6FA8FF', intensity: 0.55, dir: [0.75, 0.35, -0.55] },
    exposure: 1.1, envIntensity: 0.3,
    emissive: { window: 2.6, lamp: 2.3, lantern: 2.5, crystal: 2.2, well: 1.9, waterfall: 0.85, spark: 1.9, star: 1.4 },
    points: { house: 44, orchard: 40, well: 28, deck: 30 },
    clouds: { color: '#7C9BE0', intensity: 0.1 },
    stars: 1, fireflies: 1,
  },
};
const MOOD_KEYS = Object.keys(MOODS);

const EMISSIVE_MAT_KEY = {
  Window_Glow: 'window',
  Lantern_Core: 'lamp',
  Lantern_String: 'lantern',
  Crystal_Glow: 'crystal',
  Water_Well: 'well',
  Waterfall: 'waterfall',
  Spark: 'spark',
  Star_Core: 'star',
};
const POINT_KEYS = ['house', 'orchard', 'well', 'deck'];

/* ----------------------------------------------------------------- places */

const PLACES = [
  {
    id: 'lantern-house', index: 'Place 01', name: 'The Lantern House',
    blurb: 'Nine rooms stacked like a ship’s cabin, crowned by a glass observatory that keeps a lamp burning for late arrivals.',
    anchor: [-2.5, 6.9, -1.0],
    view: { pos: [-9.2, 9.4, 14.6], target: [-2.7, 5.4, 0.2] },
  },
  {
    id: 'hanging-orchard', index: 'Place 02', name: 'The Hanging Orchard',
    blurb: 'Pears, blossom and paper lanterns hang from the canopy. At night the branches glow from below.',
    anchor: [3.8, 5.3, -0.8],
    view: { pos: [12.4, 9.8, 11.2], target: [4.1, 4.7, 0.2] },
  },
  {
    id: 'long-stair', index: 'Place 03', name: 'The Long Stair',
    blurb: 'Twenty-one steps cut into the cliff, a brass handrail and a diving deck that ends in open air.',
    anchor: [8.6, -0.2, 3.35],
    view: { pos: [17.2, 2.8, 14.2], target: [8.7, 0.2, 2.7] },
  },
  {
    id: 'star-well', index: 'Place 04', name: 'The Star Well',
    blurb: 'An armillary of brass rings over a cold spring. Its orb gathers starlight and feeds the stream below.',
    anchor: [1.45, 2.7, 3.25],
    view: { pos: [6.6, 5.2, 12.8], target: [1.45, 2.2, 3.2] },
  },
];

/* ------------------------------------------------------------ scene setup */

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: 'high-performance', stencil: false });
} catch (err) {
  showFallback();
  throw err;
}

renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0xdfa391, 85, 330);

const camera = new THREE.PerspectiveCamera(30, 1, 0.5, 1600);
camera.position.set(15.6, 9.3, 34.5);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.rotateSpeed = 0.55;
controls.zoomSpeed = 0.7;
controls.panSpeed = 0.6;
controls.minDistance = 14;
controls.maxDistance = 140;
controls.minPolarAngle = 0.22;
controls.maxPolarAngle = 1.66;
controls.autoRotateSpeed = 0.32;
controls.target.set(-3.6, 2.2, -0.8);
controls.update();

/* ------------------------------------------------------------- light rig */

const hemi = new THREE.HemisphereLight(0xffc9a0, 0x5c4a40, 0.6);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xffa452, 3.6);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.camera.near = 4;
keyLight.shadow.camera.far = 120;
keyLight.shadow.camera.left = -17;
keyLight.shadow.camera.right = 17;
keyLight.shadow.camera.top = 18;
keyLight.shadow.camera.bottom = -17;
keyLight.shadow.bias = -0.0005;
keyLight.shadow.normalBias = 0.06;
keyLight.target.position.set(0, 1.2, 0);
scene.add(keyLight, keyLight.target);

const rimLight = new THREE.DirectionalLight(0x6f9fce, 0.9);
rimLight.target.position.set(0, 1.2, 0);
scene.add(rimLight, rimLight.target);

const pointLights = {
  house: new THREE.PointLight(0xffb45a, 14, 15, 2),
  orchard: new THREE.PointLight(0xffb15a, 10, 13, 2),
  well: new THREE.PointLight(0x6fe6ea, 5, 11, 2),
  deck: new THREE.PointLight(0xffb866, 8, 11, 2),
};
pointLights.house.position.set(-2.2, 5.6, 1.8);
pointLights.orchard.position.set(3.85, 4.3, 0.5);
pointLights.well.position.set(1.45, 2.5, 3.5);
pointLights.deck.position.set(8.2, 1.6, 3.5);
for (const key of POINT_KEYS) scene.add(pointLights[key]);

/* --------------------------------------------------------------- sky dome */

const skyUniforms = {
  uHorizon: { value: new THREE.Color('#FFC680') },
  uMid: { value: new THREE.Color('#CC8C93') },
  uZenith: { value: new THREE.Color('#17436A') },
  uHaze: { value: new THREE.Color('#DDA18C') },
  uGlowColor: { value: new THREE.Color('#FFAE5C') },
  uSunDir: { value: new THREE.Vector3(0.8, 0.13, -0.58).normalize() },
  uGlow: { value: 1.1 },
  uDisc: { value: 2.2 },
};
const skyMat = new THREE.ShaderMaterial({
  uniforms: skyUniforms,
  side: THREE.BackSide,
  depthWrite: false,
  fog: false,
  vertexShader: /* glsl */`
    varying vec3 vDir;
    void main() {
      vDir = position;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */`
    uniform vec3 uHorizon, uMid, uZenith, uHaze, uGlowColor, uSunDir;
    uniform float uGlow, uDisc;
    varying vec3 vDir;
    void main() {
      vec3 d = normalize(vDir);
      float h = d.y;
      vec3 col = mix(uHorizon, uMid, smoothstep(0.018, 0.085, h));
      col = mix(col, uZenith, smoothstep(0.065, 0.23, h));
      col = mix(uHaze, col, smoothstep(-0.22, 0.0, h));
      float s = max(dot(d, normalize(uSunDir)), 0.0);
      float halo = pow(s, 16.0) * 0.32 + pow(s, 120.0) * 0.55;
      float disc = smoothstep(0.99955, 0.99985, s) * uDisc;
      col += uGlowColor * (halo * uGlow + disc);
      gl_FragColor = vec4(col, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }
  `,
});
const skyDome = new THREE.Mesh(new THREE.SphereGeometry(520, 48, 24), skyMat);
skyDome.frustumCulled = false;
skyDome.renderOrder = -10;
scene.add(skyDome);

/* ------------------------------------------------------------------ stars */

function buildStars() {
  const count = 1100;
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  let seed = 1337;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  for (let i = 0; i < count; i++) {
    const y = 0.02 + Math.pow(rnd(), 1.25) * 0.97;
    const a = rnd() * Math.PI * 2;
    const r = Math.sqrt(Math.max(0, 1 - y * y));
    pos[i * 3] = Math.cos(a) * r * 470;
    pos[i * 3 + 1] = y * 470;
    pos[i * 3 + 2] = Math.sin(a) * r * 470;
    const warm = rnd();
    const b = 0.72 + rnd() * 0.28;
    col[i * 3] = b * (warm > 0.82 ? 1.0 : 0.86);
    col[i * 3 + 1] = b * 0.93;
    col[i * 3 + 2] = b * (warm > 0.82 ? 0.82 : 1.0);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const mat = new THREE.PointsMaterial({
    size: 2.1, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0,
    depthWrite: false, fog: false, toneMapped: false,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = -9;
  return pts;
}
const stars = buildStars();
scene.add(stars);

/* ---------------------------------------------------------------- meteors */

const meteors = [];
{
  const meteorRoot = new THREE.Group();
  scene.add(meteorRoot);
  const defs = [
    { start: [-0.42, 0.82, -0.78], drift: [0.55, -0.3, 0.05], period: 7.5, delay: 1.2, len: 34 },
    { start: [0.18, 0.9, -0.72], drift: [0.5, -0.34, 0.08], period: 11.5, delay: 5.4, len: 26 },
    { start: [-0.1, 0.62, -0.86], drift: [0.62, -0.22, 0.05], period: 9.5, delay: 8.1, len: 22 },
  ];
  for (const d of defs) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(6), 3));
    const mat = new THREE.LineBasicMaterial({ color: 0xeaf2ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false });
    const line = new THREE.Line(geo, mat);
    line.frustumCulled = false;
    meteorRoot.add(line);
    const p0 = new THREE.Vector3(...d.start).normalize().multiplyScalar(440);
    const dv = new THREE.Vector3(...d.drift).normalize();
    meteors.push({ line, geo, mat, p0, dv, period: d.period, delay: d.delay, len: d.len, travel: 120 });
  }
}

/* -------------------------------------------------------------- fireflies */

const FIREFLY_COUNT = 64;
const fireflies = (() => {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, 'rgba(255,246,200,1)');
  g.addColorStop(0.25, 'rgba(255,224,138,0.85)');
  g.addColorStop(0.6, 'rgba(255,190,90,0.22)');
  g.addColorStop(1, 'rgba(255,180,80,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const pos = new Float32Array(FIREFLY_COUNT * 3);
  const base = [];
  let seed = 4242;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  for (let i = 0; i < FIREFLY_COUNT; i++) {
    const b = {
      x: (rnd() * 2 - 1) * 9.2,
      y: 0.3 + rnd() * 6.8,
      z: (rnd() * 2 - 1) * 6.2,
      ax: 0.3 + rnd() * 0.9, ay: 0.25 + rnd() * 0.7, az: 0.3 + rnd() * 0.8,
      sx: 0.25 + rnd() * 0.5, sy: 0.3 + rnd() * 0.6, sz: 0.25 + rnd() * 0.5,
      ph: rnd() * Math.PI * 2,
    };
    base.push(b);
    pos[i * 3] = b.x; pos[i * 3 + 1] = b.y; pos[i * 3 + 2] = b.z;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.PointsMaterial({
    map: tex, size: 0.55, sizeAttenuation: true, transparent: true, opacity: 0.5,
    color: 0xffe08a, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, fog: false,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  return { pts, geo, mat, base };
})();
scene.add(fireflies.pts);

/* ------------------------------------------------------- mood interpolation */

const snapshotMakers = {};
function makeSnapshot(key) {
  const m = MOODS[key];
  return {
    skyHorizon: new THREE.Color(m.sky.horizon),
    skyMid: new THREE.Color(m.sky.mid),
    skyZenith: new THREE.Color(m.sky.zenith),
    skyHaze: new THREE.Color(m.sky.haze),
    skyGlowColor: new THREE.Color(m.sky.glowColor),
    skySunDir: new THREE.Vector3(...m.sky.sunDir).normalize(),
    skyGlow: m.sky.glow,
    skyDisc: m.sky.disc,
    fogColor: new THREE.Color(m.fog.color),
    fogNear: m.fog.near,
    fogFar: m.fog.far,
    hemiSky: new THREE.Color(m.hemi.sky),
    hemiGround: new THREE.Color(m.hemi.ground),
    hemiIntensity: m.hemi.intensity,
    keyColor: new THREE.Color(m.key.color),
    keyIntensity: m.key.intensity,
    keyDir: new THREE.Vector3(...m.key.dir).normalize(),
    rimColor: new THREE.Color(m.rim.color),
    rimIntensity: m.rim.intensity,
    rimDir: new THREE.Vector3(...m.rim.dir).normalize(),
    exposure: m.exposure,
    envIntensity: m.envIntensity,
    cloudColor: new THREE.Color(m.clouds.color),
    cloudIntensity: m.clouds.intensity,
    stars: m.stars,
    fireflies: m.fireflies,
    emissive: { ...m.emissive },
    points: { ...m.points },
  };
}
for (const key of MOOD_KEYS) snapshotMakers[key] = makeSnapshot(key);

function cloneSnapshot(s) {
  const o = {};
  for (const k in s) {
    const v = s[k];
    if (v && v.isColor) o[k] = v.clone();
    else if (v && v.isVector3) o[k] = v.clone();
    else if (typeof v === 'number') o[k] = v;
    else if (v && typeof v === 'object') o[k] = { ...v };
  }
  return o;
}
function lerpSnapshot(cur, tgt, k) {
  for (const key in tgt) {
    const tv = tgt[key];
    const cv = cur[key];
    if (typeof tv === 'number') cur[key] = cv + (tv - cv) * k;
    else if (tv && tv.isColor) cv.lerp(tv, k);
    else if (tv && tv.isVector3) cv.lerp(tv, k).normalize();
    else if (tv && typeof tv === 'object') {
      for (const sub in tv) cv[sub] = cv[sub] + (tv[sub] - cv[sub]) * k;
    }
  }
}

/* --------------------------------------------------- dynamic scene pieces */

const materials = {};
let modelRoot = null;
let modelReady = false;

function buildEnvTexture(snap) {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 256;
  const ctx = c.getContext('2d');
  const css = (col) => `#${col.getHexString()}`;
  const grad = ctx.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, css(snap.skyZenith));
  grad.addColorStop(0.36, css(snap.skyMid));
  grad.addColorStop(0.52, css(snap.skyHorizon));
  grad.addColorStop(0.62, css(snap.skyHaze));
  grad.addColorStop(1, css(snap.skyHaze));
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 256);
  // sun / moon bloom on the equirect map
  const dir = snap.skySunDir;
  const u = (Math.atan2(dir.x, -dir.z) / (Math.PI * 2) + 0.5) * 512;
  const v = (0.5 - Math.asin(Math.max(-1, Math.min(1, dir.y))) / Math.PI) * 256;
  const sx = ((u % 512) + 512) % 512;
  const sg = ctx.createRadialGradient(sx, v, 0, sx, v, 110);
  sg.addColorStop(0, 'rgba(255,255,255,0.95)');
  sg.addColorStop(0.12, 'rgba(255,236,200,0.7)');
  sg.addColorStop(1, 'rgba(255,220,180,0)');
  ctx.fillStyle = sg;
  ctx.fillRect(sx - 120, 0, 240, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const pmrem = new THREE.PMREMGenerator(renderer);
let envRT = null;
function refreshEnvironment(snap) {
  const tex = buildEnvTexture(snap);
  const rt = pmrem.fromEquirectangular(tex);
  tex.dispose();
  scene.environment = rt.texture;
  if (envRT) envRT.dispose();
  envRT = rt;
}

const FRONT_SIDE_MATS = new Set([
  'Brass', 'Brass_Aged', 'Iron_Dark', 'Iron_Teal', 'Canvas_Cream', 'Roof_Patina', 'Wood_Dark', 'Wood_Light',
  'Rock_Cliff', 'Earth_Edge', 'Grass_Meadow', 'Stone_Path', 'Plaster_Warm', 'Cloud', 'Cloud_Soft', 'Water_Stream',
  'Water_Well', 'Waterfall', 'Window_Glow', 'Pears', 'Berries', 'Bark', 'Lantern_Core', 'Lantern_String',
  'Crystal_Glow', 'Glass_Lantern', 'Signal_Apricot',
]);
const CLOUD_MATS = new Set(['Cloud', 'Cloud_Soft']);

function prepareModel(gltf) {
  const src = gltf.scene;
  src.updateMatrixWorld(true);

  // merge static meshes by material: ~1700 draw calls collapse to ~40
  const buckets = new Map();
  src.traverse((obj) => {
    if (!obj.isMesh) return;
    const mat = obj.material;
    const key = mat.name || mat.uuid;
    let bucket = buckets.get(key);
    if (!bucket) { bucket = { mat, geos: [] }; buckets.set(key, bucket); }
    let geo = obj.geometry.index ? obj.geometry.toNonIndexed() : obj.geometry.clone();
    for (const name of Object.keys(geo.attributes)) {
      if (name !== 'position' && name !== 'normal') geo.deleteAttribute(name);
    }
    geo.applyMatrix4(obj.matrixWorld);
    bucket.geos.push(geo);
  });

  modelRoot = new THREE.Group();
  modelRoot.name = 'Aerolith';
  for (const [name, bucket] of buckets) {
    const mat = bucket.mat;
    materials[name] = mat;
    let merged;
    try { merged = mergeGeometries(bucket.geos, false); } catch (e) { merged = null; }
    if (!merged) { console.warn('merge failed for', name); continue; }
    for (const g of bucket.geos) g.dispose();
    merged.computeBoundingSphere();
    const mesh = new THREE.Mesh(merged, mat);
    mesh.name = 'merged_' + name;

    const isCloud = CLOUD_MATS.has(name);
    const isGlass = name === 'Glass_Lantern';
    mesh.castShadow = !isCloud && !isGlass && name !== 'Spark' && name !== 'Star_Core' && name !== 'Flower_White' && name !== 'Flower_Pink' && name !== 'Flower_Yellow';
    mesh.receiveShadow = !isCloud;
    mesh.frustumCulled = true;

    mat.side = FRONT_SIDE_MATS.has(name) ? THREE.FrontSide : THREE.DoubleSide;
    if (mat.isMeshStandardMaterial) {
      if (FRONT_SIDE_MATS.has(name)) mat.shadowSide = THREE.FrontSide;
      mat.envMapIntensity = 1.0;
    }
    if (isGlass) {
      mat.transparent = true;
      mat.opacity = 0.3;
      mat.depthWrite = false;
      mat.roughness = 0.08;
      mat.metalness = 0;
      mat.envMapIntensity = 1.4;
      mesh.renderOrder = 2;
    }
    if (name === 'Brass' || name === 'Brass_Aged') mat.envMapIntensity = 1.5;
    if (name === 'Water_Stream' || name === 'Water_Well') { mat.roughness = 0.12; mat.envMapIntensity = 1.3; }
    if (EMISSIVE_MAT_KEY[name]) mat.userData.baseEmissive = mat.emissiveIntensity || 1;
    modelRoot.add(mesh);
  }
  scene.add(modelRoot);
  modelReady = true;

  // start the sky/lights at the snapshot already applied, then fetch env map
  refreshEnvironment(targetSnap);
}

/* ------------------------------------------------------------ mood control */

let currentMood = 'amber-hour';
{
  const q = new URLSearchParams(window.location.search).get('mood');
  if (q && MOODS[q]) currentMood = q;
}
let targetSnap = cloneSnapshot(snapshotMakers[currentMood]);
let curSnap = cloneSnapshot(snapshotMakers[currentMood]);
let envRefreshTimer = 0;
let firstEnvDone = false;

function applySnapshot(s) {
  skyUniforms.uHorizon.value.copy(s.skyHorizon);
  skyUniforms.uMid.value.copy(s.skyMid);
  skyUniforms.uZenith.value.copy(s.skyZenith);
  skyUniforms.uHaze.value.copy(s.skyHaze);
  skyUniforms.uGlowColor.value.copy(s.skyGlowColor);
  skyUniforms.uSunDir.value.copy(s.skySunDir);
  skyUniforms.uGlow.value = s.skyGlow;
  skyUniforms.uDisc.value = s.skyDisc;

  scene.fog.color.copy(s.fogColor);
  scene.fog.near = s.fogNear;
  scene.fog.far = s.fogFar;

  hemi.color.copy(s.hemiSky);
  hemi.groundColor.copy(s.hemiGround);
  hemi.intensity = s.hemiIntensity;

  keyLight.color.copy(s.keyColor);
  keyLight.intensity = s.keyIntensity;
  keyLight.position.copy(s.keyDir).multiplyScalar(46);
  rimLight.color.copy(s.rimColor);
  rimLight.intensity = s.rimIntensity;
  rimLight.position.copy(s.rimDir).multiplyScalar(46);

  renderer.toneMappingExposure = s.exposure;
  scene.environmentIntensity = s.envIntensity;

  stars.material.opacity = s.stars;
  stars.visible = s.stars > 0.01;
  fireflies.mat.opacity = s.fireflies;
  fireflies.pts.visible = s.fireflies > 0.01;

  for (const key of POINT_KEYS) pointLights[key].intensity = s.points[key];

  for (const name in EMISSIVE_MAT_KEY) {
    const mat = materials[name];
    if (!mat) continue;
    const base = mat.userData.baseEmissive || 1;
    mat.emissiveIntensity = base * s.emissive[EMISSIVE_MAT_KEY[name]];
  }
  for (const name of CLOUD_MATS) {
    const mat = materials[name];
    if (!mat) continue;
    mat.emissive.copy(s.cloudColor);
    mat.emissiveIntensity = s.cloudIntensity;
  }
}

function setMood(key, { immediate = false, silent = false } = {}) {
  if (!MOODS[key]) return;
  currentMood = key;
  targetSnap = cloneSnapshot(snapshotMakers[key]);
  body.dataset.mood = key;
  moodLine.textContent = MOODS[key].line;
  for (const btn of dialBtns) {
    const on = btn.dataset.mood === key;
    btn.setAttribute('aria-checked', String(on));
    btn.tabIndex = on ? 0 : -1;
  }
  weatherButtonState();
  if (immediate) {
    curSnap = cloneSnapshot(snapshotMakers[key]);
    applySnapshot(curSnap);
    if (modelReady) refreshEnvironment(targetSnap);
  } else if (modelReady) {
    window.clearTimeout(envRefreshTimer);
    envRefreshTimer = window.setTimeout(() => refreshEnvironment(targetSnap), 420);
  }
  if (!silent) {
    const url = new URL(window.location.href);
    url.searchParams.set('mood', key);
    window.history.replaceState(null, '', url);
  }
}

function weatherButtonState() {
  // reflects the weather in the URL so a reload reproduces the scene
  document.title = `Aerolith — ${MOODS[currentMood].label ?? currentMood.replace('-', ' ')}`;
}
for (const key of MOOD_KEYS) MOODS[key].label = key === 'first-light' ? 'first light' : key === 'amber-hour' ? 'amber hour' : 'starfall';

dialBtns.forEach((btn, i) => {
  btn.addEventListener('click', () => setMood(btn.dataset.mood));
  btn.addEventListener('keydown', (e) => {
    if (!['ArrowRight', 'ArrowDown', 'ArrowLeft', 'ArrowUp'].includes(e.key)) return;
    e.preventDefault();
    const dir = (e.key === 'ArrowRight' || e.key === 'ArrowDown') ? 1 : -1;
    const next = dialBtns[(i + dir + dialBtns.length) % dialBtns.length];
    next.focus();
    setMood(next.dataset.mood);
  });
});
window.addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const tag = (e.target && e.target.tagName) || '';
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  if (e.key === '1') setMood('first-light');
  else if (e.key === '2') setMood('amber-hour');
  else if (e.key === '3') setMood('starfall');
});

/* ------------------------------------------------------ responsive camera */

const HOME_DESKTOP = { pos: new THREE.Vector3(15.6, 9.3, 34.5), target: new THREE.Vector3(-3.6, 2.2, -0.8), fov: 30 };
let home = { pos: HOME_DESKTOP.pos.clone(), target: HOME_DESKTOP.target.clone(), fov: 30 };
let atHome = true;
let focusedPlace = null;

function computeHome(width, height) {
  const aspect = width / Math.max(1, height);
  if (aspect >= 1.15) {
    // landscape: keep the horizontal field of the 37.5 mm Blender camera
    const hTan = Math.tan(THREE.MathUtils.degToRad(51.3 / 2));
    const vfov = 2 * Math.atan(hTan / aspect);
    let k = 1;
    if (aspect < 1.45) k = 1.08;
    const target = new THREE.Vector3(-3.6, 2.2, -0.8);
    const pos = new THREE.Vector3(15.6, 9.3, 34.5).sub(target).multiplyScalar(k).add(target);
    return { pos, target, fov: THREE.MathUtils.radToDeg(vfov) };
  }
  const fov = aspect >= 0.9 ? 36 : 46;
  const vTan = Math.tan(THREE.MathUtils.degToRad(fov / 2));
  const hTan = vTan * aspect;
  // distance so the island (plus airship) spans the frame in portrait
  const dist = (MODEL_WIDTH_UNITS * 0.5) / hTan * 1.02;
  const target = aspect >= 0.9 ? new THREE.Vector3(-2.4, 2.6, -0.8) : new THREE.Vector3(-0.2, 3.3, -0.8);
  const dir = new THREE.Vector3(15.6, 9.3, 34.5).sub(new THREE.Vector3(-3.6, 2.2, -0.8)).normalize();
  const pos = target.clone().addScaledVector(dir, dist);
  return { pos, target, fov };
}

function resize() {
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.setSize(w, h, false);
  const newHome = computeHome(w, h);
  home = newHome;
  homeFov = newHome.fov;

  if (focusedPlace) {
    // keep current focus, just refresh the projection
    camera.fov = newHome.fov;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    return;
  }
  if (atHome) {
    camera.fov = home.fov;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (!tween.active) {
      camera.position.copy(home.pos);
      controls.target.copy(home.target);
      controls.update();
    }
  } else {
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
}
let homeFov = 30;

/* ---------------------------------------------------------- camera tween */

const tween = {
  active: false, t: 0, dur: 1.5,
  fromPos: new THREE.Vector3(), toPos: new THREE.Vector3(),
  fromTarget: new THREE.Vector3(), toTarget: new THREE.Vector3(),
  arc: 1.5,
};
const _ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

function flyTo(pos, target, { dur = 1.5, arc = 1.5 } = {}) {
  if (reduceMotion) {
    tween.active = false;
    controls.enabled = true;
    camera.position.copy(pos);
    controls.target.copy(target);
    controls.update();
    return;
  }
  tween.fromPos.copy(camera.position);
  tween.fromTarget.copy(controls.target);
  tween.toPos.copy(pos);
  tween.toTarget.copy(target);
  tween.t = 0;
  tween.dur = dur;
  tween.arc = arc;
  tween.active = true;
  controls.autoRotate = false;
  controls.enabled = false;
}

function cancelTween() {
  if (tween.active) {
    tween.active = false;
    controls.enabled = true;
  }
}
canvas.addEventListener('pointerdown', cancelTween, { capture: true });
canvas.addEventListener('wheel', cancelTween, { capture: true, passive: true });

/* --------------------------------------------------------------- hotspots */

const hotspotBtns = new Map();
function buildHotspots() {
  for (const p of PLACES) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'hotspot';
    btn.dataset.place = p.id;
    btn.setAttribute('aria-pressed', 'false');
    btn.setAttribute('aria-label', `Move closer to ${p.name}`);
    btn.innerHTML = `<span class="hotspot__dot" aria-hidden="true"></span><span class="hotspot__label">${p.name}</span>`;
    btn.addEventListener('click', () => focusPlace(p.id));
    hotspotsEl.appendChild(btn);
    hotspotBtns.set(p.id, btn);
  }
}

function placePose(p) {
  const aspect = window.innerWidth / Math.max(1, window.innerHeight);
  let k = 1;
  if (aspect < 0.9) k = 1.62;
  else if (aspect < 1.15) k = 1.28;
  else if (aspect < 1.45) k = 1.1;
  const target = new THREE.Vector3(...p.view.target);
  const pos = new THREE.Vector3(...p.view.pos);
  if (aspect < 0.9) target.x -= 0.2;
  pos.sub(target).multiplyScalar(k).add(target);
  return { pos, target };
}

function focusPlace(id) {
  const p = PLACES.find((x) => x.id === id);
  if (!p) return;
  focusedPlace = id;
  atHome = false;
  const pose = placePose(p);
  camera.fov = home.fov;
  camera.updateProjectionMatrix();
  flyTo(pose.pos, pose.target, { dur: 1.55, arc: 2.2 });
  for (const [pid, btn] of hotspotBtns) {
    btn.setAttribute('aria-pressed', String(pid === id));
    btn.classList.add('is-hidden');
  }
  placeIndex.textContent = p.index;
  placeName.textContent = p.name;
  placeBlurb.textContent = p.blurb;
  placeCard.hidden = false;
  placeCard.style.animation = 'none';
  void placeCard.offsetWidth;
  placeCard.style.animation = '';
  syncAutoRotate();
}

function goHome() {
  focusedPlace = null;
  atHome = true;
  placeCard.hidden = true;
  for (const [, btn] of hotspotBtns) {
    btn.setAttribute('aria-pressed', 'false');
    btn.classList.remove('is-hidden');
  }
  camera.fov = home.fov;
  camera.updateProjectionMatrix();
  flyTo(home.pos, home.target, { dur: 1.6, arc: 2.6 });
  syncAutoRotate();
}
placeBack.addEventListener('click', goHome);
resetBtn.addEventListener('click', goHome);

const _v = new THREE.Vector3();
function updateHotspots() {
  const w = window.innerWidth;
  const h = window.innerHeight;
  for (const p of PLACES) {
    const btn = hotspotBtns.get(p.id);
    if (!btn) continue;
    _v.set(p.anchor[0], p.anchor[1], p.anchor[2]).project(camera);
    const behind = _v.z > 1.0;
    const x = (_v.x * 0.5 + 0.5) * w;
    const y = (-_v.y * 0.5 + 0.5) * h;
    const off = behind || x < 24 || x > w - 24 || y < 70 || y > h - 110;
    if (off && !focusedPlace) btn.classList.add('is-hidden');
    else if (!focusedPlace && !off) btn.classList.remove('is-hidden');
    btn.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`;
  }
}

/* ------------------------------------------------------------- drift mode */

let drift = !reduceMotion;
controls.autoRotate = drift;

function syncAutoRotate() {
  // drift only when the visitor is not inspecting a single place
  controls.autoRotate = drift && !focusedPlace && !tween.active;
}
controls.addEventListener('start', () => { if (!tween.active) atHome = false; });
function syncDriftButton() {
  driftToggle.setAttribute('aria-pressed', String(drift));
}
driftToggle.addEventListener('click', () => {
  drift = !drift;
  syncDriftButton();
  syncAutoRotate();
});
syncDriftButton();

/* ------------------------------------------------------------------ loader */

function showFallback() {
  fallbackEl.hidden = false;
  loaderEl.style.display = 'none';
  body.classList.add('is-ready');
}

let loadProgress = 0;
function setProgress(frac) {
  const pct = Math.max(0, Math.min(100, Math.round(frac * 100)));
  if (pct === loadProgress) return;
  loadProgress = pct;
  loaderBar.style.width = pct + '%';
  loaderPct.textContent = pct + '%';
}

const gltfLoader = new GLTFLoader();
gltfLoader.load(
  MODEL_URL,
  (gltf) => {
    try {
      setProgress(1);
      prepareModel(gltf);
      setMood(currentMood, { immediate: true, silent: true });
      resize();
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          body.classList.add('is-ready');
        });
      });
    } catch (err) {
      console.error(err);
      showFallback();
    }
  },
  (evt) => {
    if (evt.lengthComputable && evt.total > 0) setProgress(evt.loaded / evt.total);
    else if (evt.loaded) setProgress(Math.min(0.95, evt.loaded / 6.2e6));
  },
  (err) => {
    console.error('Failed to load model', err);
    showFallback();
  },
);

/* ------------------------------------------------------------------- loop */

const clock = new THREE.Clock();
let elapsed = 0;

function updateMeteors(time, starWeight) {
  const active = starWeight > 0.05;
  for (const m of meteors) {
    if (!active) { m.mat.opacity = 0; m.line.visible = false; continue; }
    const local = (time - m.delay) % m.period;
    const phase = local / 1.35;
    if (local < 0 || phase > 1) { m.mat.opacity = 0; m.line.visible = false; continue; }
    const head = _v.copy(m.p0).addScaledVector(m.dv, m.travel * (phase * 0.85 + 0.1));
    const pos = m.geo.attributes.position;
    pos.setXYZ(0, head.x, head.y, head.z);
    pos.setXYZ(1, head.x - m.dv.x * m.len, head.y - m.dv.y * m.len, head.z - m.dv.z * m.len);
    pos.needsUpdate = true;
    m.line.visible = true;
    m.mat.opacity = Math.sin(Math.PI * Math.min(1, phase)) * 0.9 * starWeight;
  }
}

function updateFireflies(time) {
  const pos = fireflies.geo.attributes.position;
  for (let i = 0; i < FIREFLY_COUNT; i++) {
    const b = fireflies.base[i];
    pos.setXYZ(
      i,
      b.x + Math.sin(time * b.sx + b.ph) * b.ax,
      b.y + Math.sin(time * b.sy + b.ph * 1.7) * b.ay,
      b.z + Math.cos(time * b.sz + b.ph * 0.6) * b.az,
    );
  }
  pos.needsUpdate = true;
}

function frame() {
  const dt = Math.min(clock.getDelta(), 0.05);
  elapsed += dt;

  // ease the live weather state toward the selected mood
  const k = 1 - Math.exp(-dt * 3.1);
  lerpSnapshot(curSnap, targetSnap, k);
  applySnapshot(curSnap);

  if (tween.active) {
    tween.t += dt / tween.dur;
    const t = Math.min(1, tween.t);
    const s = _ease(t);
    camera.position.lerpVectors(tween.fromPos, tween.toPos, s);
    camera.position.y += Math.sin(Math.PI * s) * tween.arc;
    controls.target.lerpVectors(tween.fromTarget, tween.toTarget, s);
    camera.lookAt(controls.target);
    if (t >= 1) {
      tween.active = false;
      controls.enabled = true;
      syncAutoRotate();
      controls.update();
    }
  } else {
    controls.update();
  }

  if (modelReady) {
    updateHotspots();
    updateMeteors(elapsed + 30, curSnap.stars);
    updateFireflies(elapsed);
  }

  skyDome.position.set(0, 0, 0);
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}

/* ------------------------------------------------------------------- boot */

buildHotspots();
setMood(currentMood, { immediate: true, silent: true });
window.addEventListener('resize', resize);
resize();
requestAnimationFrame(frame);

// If the GLB is already cached or takes long, keep the user informed.
window.setTimeout(() => {
  if (!modelReady && !fallbackEl.hidden) return;
  if (!modelReady) setProgress(Math.max(loadProgress, 0.08));
}, 1200);

// expose a tiny debug surface for verification scripts
window.__aerolith = {
  setMood: (k) => setMood(k),
  focusPlace,
  goHome,
  get ready() { return modelReady && body.classList.contains('is-ready'); },
  get mood() { return currentMood; },
  renderer,
  scene,
  camera,
  controls,
};

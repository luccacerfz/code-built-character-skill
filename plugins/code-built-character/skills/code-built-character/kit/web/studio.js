// Studio stills of a built character, framed like a collectible-figurine product plate: grey sweep, long lens a little
// above eye level, soft key + soft fill + faint rim, matte painted surfaces, ambient occlusion, no bloom.
//   ?id=witchdoctor  &view=ref|front|side|back|turn|three|face  &clay=1  &ao=0  &tone=neutral|agx|aces  &clip=idle&t=0  &play=1
// window.studio drives it from outside; studio.save(name) writes review/studio/<name>.png.
// The numbers (light positions, AO radius, shadow bias) were tuned on a 1.5 m figure and are scaled by height / 1.5.
// Play mode runs the real clips (with the viewer's blending and the effects) under the same light, with a
// camera framed once over every clip so it never pumps; studio.record() writes the frames of a showreel.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { HueSaturationShader } from 'three/addons/shaders/HueSaturationShader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { Animator } from './animator.js';

const params = new URLSearchParams(location.search);
const state = {
  id: params.get('id') || 'witchdoctor', view: params.get('view') || 'ref', clay: params.get('clay') === '1', ao: params.get('ao') !== '0',
  tone: params.get('tone') || 'neutral', clip: params.get('clip') || 'idle', t: Number(params.get('t') || 0),
  play: params.get('play') === '1', spin: params.get('spin') === '1',
};
const TONES = { neutral: THREE.NeutralToneMapping, agx: THREE.AgXToneMapping, aces: THREE.ACESFilmicToneMapping };
// turn of each figure (degrees); two entries put front and back side by side
// front, side and back are true orthogonal turns (0, 90, 180): the ones to hold against a front / side / back
// reference plate. `turn` puts the three side by side, like a turnaround sheet.
const VIEWS = { ref: [22, 158], front: [0], side: [90], back: [180], turn: [0, 90, 180], three: [28], face: [14] };
// close views for judging relief: where to look inside the figure's box (fractions) and how tall a slice to show.
// A character adds its own in its module (VIEW = dict(close={name: dict(at=[x, y], span=, pitch=, turn=)})).
const CLOSE = { face: { at: [0.5, 0.62], span: 0.55, pitch: 5 } };

const canvas = document.querySelector('#view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(18, 16 / 9, 0.1, 80);
const controls = new OrbitControls(camera, canvas);
controls.enablePan = false;

// ------------------------------------------------------------------ the sweep
function sweep() {
  const c = document.createElement('canvas');
  c.width = 640; c.height = 360;
  const g = c.getContext('2d');
  const r = g.createRadialGradient(320, 150, 20, 320, 180, 400);
  r.addColorStop(0, '#9a9998'); r.addColorStop(0.55, '#858483'); r.addColorStop(1, '#696969');
  g.fillStyle = r; g.fillRect(0, 0, 640, 360);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
scene.background = sweep();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.42;

scene.add(new THREE.HemisphereLight('#e6ebf5', '#8d6f5e', 0.85));
const key = new THREE.DirectionalLight('#fff0dc', 2.35);
key.position.set(-1.9, 5.2, 2.9);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
Object.assign(key.shadow.camera, { left: -4, right: 4, top: 4, bottom: -2, near: 0.5, far: 14 });
key.shadow.bias = -0.0003;
key.shadow.normalBias = 0.015;
key.shadow.radius = 7;
const rim = new THREE.DirectionalLight('#cddcff', 1.5);
rim.position.set(3.4, 2.2, -3.2);
scene.add(key, rim);

const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.ShadowMaterial({ opacity: 0.12 }));
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);
const blob = (() => {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  const r = g.createRadialGradient(64, 64, 4, 64, 64, 64);
  r.addColorStop(0, 'rgba(20,16,14,.55)'); r.addColorStop(0.55, 'rgba(20,16,14,.22)'); r.addColorStop(1, 'rgba(20,16,14,0)');
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  const map = new THREE.CanvasTexture(c);
  return new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false });
})();

// ------------------------------------------------------------------ the painted-figurine surface
const rimUniforms = { rimColor: { value: new THREE.Color('#dbe6ff') }, rimPower: { value: 3.2 }, rimGain: { value: 0.16 } };
/** Matte vinyl: high roughness, a faint view-dependent rim, and the baked region ids deciding what shines. */
function figurine(material, shine) {
  material.roughness = 0.8;
  material.metalness = 0;
  material.envMapIntensity = 1;
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, rimUniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float _region;\nvarying float vRegion;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRegion = _region;');
    const pick = (list) => list.map(([id, v]) => `if (abs(vRegion - ${id}.0) < 0.5) f = ${v.toFixed(3)};`).join('\n');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
varying float vRegion;
uniform vec3 rimColor; uniform float rimPower, rimGain;
float regionRoughness(float f) { ${pick(shine.rough)} return f; }
float regionMetalness(float f) { ${pick(shine.metal)} return f; }`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = regionRoughness(roughnessFactor);')
      .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor = regionMetalness(metalnessFactor);')
      .replace('#include <opaque_fragment>', `float rimF = pow(1.0 - saturate(dot(normal, geometryViewDir)), rimPower);
outgoingLight += rimColor * rimF * rimGain * (0.35 + diffuseColor.rgb);
#include <opaque_fragment>`);
  };
  material.customProgramCacheKey = () => 'figurine';
  material.needsUpdate = true;
}
/** Per-region gloss, from the build's region table: the figure is matte except metal, eyes and glass. */
function shineTable(regions) {
  const rough = [], metal = [];
  for (const r of regions) {
    if (r.name === 'metal') { rough.push([r.id, 0.45]); metal.push([r.id, 0.72]); }
    if (r.name === 'eyes') rough.push([r.id, 0.22]);
    if (r.name === 'glass' || r.name === 'liquid') rough.push([r.id, 0.14]);
    if (r.name === 'skin' || r.name === 'hair') rough.push([r.id, 0.7]);
    if (r.name === 'feather') rough.push([r.id, 0.55]);
  }
  return { rough: rough.length ? rough : [[99, 1]], metal: metal.length ? metal : [[99, 0]] };
}
const clayMaterial = new THREE.MeshStandardMaterial({ color: '#c3bcb2', roughness: 0.74, metalness: 0 });

// ------------------------------------------------------------------ the figures
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 }));
composer.addPass(new RenderPass(scene, camera));
const gtao = new GTAOPass(scene, camera, 1, 1);
gtao.updateGtaoMaterial({ radius: 0.16, distanceExponent: 1, thickness: 0.6, scale: 1.1, samples: 24 });
gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16 });
gtao.blendIntensity = 0.82;
composer.addPass(gtao);
composer.addPass(new OutputPass());
const grade = new ShaderPass(HueSaturationShader);                 // a touch calmer, like the reference plate
grade.uniforms.saturation.value = -0.08;
composer.addPass(grade);
// the effect quads must not write into the occlusion's depth and normals
let glowing = [];
const occlude = gtao.render.bind(gtao);
gtao.render = (...args) => {
  const lit = glowing.filter((m) => m.visible);
  lit.forEach((m) => { m.visible = false; });
  occlude(...args);
  lit.forEach((m) => { m.visible = true; });
};

const figures = [], effects = [];
let source, meta, scale = 1;

async function load() {
  meta = await fetch(`./assets/${state.id}.json`).then((r) => r.json());
  const data = await fetch(`./assets/${state.id}.glb`).then((r) => r.arrayBuffer());
  source = await new GLTFLoader().parseAsync(data, './assets/');
  scale = (meta.height || 1.5) / 1.5;
  gtao.updateGtaoMaterial({ radius: 0.16 * scale, distanceExponent: 1, thickness: 0.6 * scale, scale: 1.1, samples: 24 });
  key.shadow.normalBias = 0.015 * scale;
  for (const [name, c] of Object.entries(meta.view?.close || {})) {
    CLOSE[name] = c;
    VIEWS[name] = [c.turn ?? 22];
    const b = document.createElement('button');
    b.dataset.view = name; b.textContent = name;
    document.querySelector('#views').append(b);
  }
  const clipBar = document.querySelector('#clips');
  for (const name of Object.keys(meta.clips)) {
    const b = document.createElement('button');
    b.dataset.clip = name; b.textContent = meta.clips[name].title || name;
    clipBar.append(b);
  }
  const blended = new Set(meta.materials.filter((m) => m.blend).map((m) => m.name));
  const shine = shineTable(meta.regions || []);
  const done = new Set();
  source.scene.traverse((o) => {
    if (!o.isMesh) return;
    o.frustumCulled = false;
    if (blended.has(o.material.name)) { o.userData.effect = true; o.visible = false; effects.push(o); return; }
    o.castShadow = o.receiveShadow = true;
    if (!done.has(o.material)) { figurine(o.material, shine); done.add(o.material); }
  });
  const textures = new THREE.TextureLoader();
  for (const mesh of effects) {                              // same unlit materials as the viewer's
    const info = meta.materials.find((m) => m.name === mesh.material.name);
    const map = await textures.loadAsync(`./assets/tex/${info.basecolor}`);
    Object.assign(map, { colorSpace: THREE.SRGBColorSpace, flipY: false });
    const additive = info.blend === 'additive';
    mesh.material = new THREE.MeshBasicMaterial({ name: info.name, map, transparent: true, depthWrite: false,
      side: THREE.DoubleSide, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending });
    if (additive) mesh.material.color.setScalar(0.72 + 0.22 * (info.strength || 1));
    mesh.renderOrder = additive ? 3 : 2;
  }
}

function figure(index) {
  while (figures.length <= index) {
    const root = SkeletonUtils.clone(source.scene);
    const group = new THREE.Group();
    const spin = new THREE.Group();
    spin.add(root);
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), blob);
    shadow.rotation.x = -Math.PI / 2;
    shadow.position.y = 0.002;
    group.add(spin, shadow);
    scene.add(group);
    // kept on the object, not in userData: cloning serialises userData and would turn a material into JSON
    root.traverse((o) => { if (o.isMesh) o.paintedMaterial = o.material; });
    figures.push({ group, spin, root, shadow, mixer: new THREE.AnimationMixer(root) });
  }
  return figures[index];
}

function pose(f) {
  const clip = source.animations.find((c) => c.name === state.clip) || source.animations[0];
  f.mixer.stopAllAction();
  const action = f.mixer.clipAction(clip);
  action.play();
  f.mixer.setTime(Math.min(state.t, clip.duration - 1e-4));
}

/** World box of the posed, visible solid meshes (collapsed props are skipped). */
function boxOf(root, only) {
  const box = new THREE.Box3(), one = new THREE.Box3(), size = new THREE.Vector3();
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (!o.isSkinnedMesh || o.userData.effect || (only && !only.test(o.name))) return;
    o.skeleton.update();
    o.computeBoundingBox();
    one.copy(o.boundingBox).applyMatrix4(o.matrixWorld);
    if (one.getSize(size).length() > 0.16 * (meta?.height || 1.5)) box.union(one);     // small collapsed props are skipped
  });
  return box;
}

function arrange() {
  const turns = VIEWS[state.view] || VIEWS.ref;
  figures.forEach((f, i) => { f.group.visible = i < turns.length; });
  const boxes = turns.map((deg, i) => {
    const f = figure(i);
    f.group.visible = true;
    f.group.position.set(0, 0, 0);
    f.spin.rotation.y = THREE.MathUtils.degToRad(deg);
    pose(f);
    f.root.traverse((o) => {
      if (o.isMesh && !o.userData.effect) o.material = state.clay ? clayMaterial : o.paintedMaterial;
    });
    return boxOf(f.group);
  });
  const gap = 0.12;
  const widths = boxes.map((b) => b.max.x - b.min.x);
  const total = widths.reduce((s, w) => s + w, 0) + gap * (turns.length - 1);
  let x = -total / 2;
  const all = new THREE.Box3();
  boxes.forEach((b, i) => {
    const f = figures[i], shift = x - b.min.x;
    f.group.position.x = shift;
    const mid = b.getCenter(new THREE.Vector3());
    f.shadow.position.x = mid.x * 0.3;
    f.shadow.scale.set((b.max.x - b.min.x) * 0.95, (b.max.z - b.min.z) * 0.9, 1);
    all.union(b.clone().translate(new THREE.Vector3(shift, 0, 0)));
    x += widths[i] + gap;
  });
  frame(all);
}

function frame(box, pull = 1) {
  const size = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
  const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  let dist = Math.max(size.y / 2 / half, size.x / 2 / (half * camera.aspect)) * 1.12 + size.z / 2;
  dist *= pull;
  const target = new THREE.Vector3(mid.x, mid.y, mid.z);
  const close = CLOSE[state.view];
  if (close) {
    target.set(box.min.x + size.x * close.at[0], box.min.y + size.y * close.at[1], mid.z + 0.07 * size.y);
    dist = (size.y * close.span) / 2 / half;
  }
  const pitch = THREE.MathUtils.degToRad(close ? close.pitch : 11);
  camera.position.set(target.x, target.y + Math.sin(pitch) * dist, target.z + Math.cos(pitch) * dist);
  controls.target.copy(target);
  controls.update();
}

// ------------------------------------------------------------------ play mode
let live = null;                                             // { f, animator, token, box }
/** Every clip once, loops for at least two seconds, then back to idle. */
const reelOf = () => [...Object.entries(meta.clips).map(([n, c]) => [n, c.loop ? Math.max(c.duration, 2.4) : c.duration + 0.5]), ['idle', 1.0]];
const YAW = THREE.MathUtils.degToRad(24);
const PULL = 0.86;                                            // the union box is loose: come closer

/** Where the figure itself goes, over the clips: the camera is framed on this, once, so it never pumps. Thrown
 *  props are left out, and so is a "deploy" entrance, which may start off screen on purpose. */
function reach(f) {
  const all = new THREE.Box3();
  for (const clip of source.animations) {
    if (clip.name === 'deploy') continue;
    for (let i = 0; i < 6; i++) {
      f.mixer.stopAllAction();
      f.mixer.clipAction(clip).play();
      f.mixer.setTime(clip.duration * (i / 6));
      all.union(boxOf(f.group, /_LOD0$/));
    }
  }
  f.mixer.stopAllAction();
  all.min.y = -0.12 * (meta.height || 1.5);                   // floor room for the effects
  all.max.y = Math.min(all.max.y, 1.6 * (meta.height || 1.5));
  return all;
}

function startPlay() {
  stopPlay();
  figures.forEach((g) => { g.group.visible = false; });
  const f = figure(0);
  f.group.visible = true;
  f.group.position.set(0, 0, 0);
  f.spin.rotation.y = YAW;
  const mine = [];
  f.root.traverse((o) => {
    if (!o.isMesh) return;
    if (o.userData.effect) { mine.push(o); return; }
    o.material = state.clay ? clayMaterial : o.paintedMaterial;
  });
  const box = reach(f);
  mine.forEach((m) => { m.visible = !state.clay; });
  glowing = mine;
  f.shadow.position.x = 0;
  f.shadow.scale.set(1.25 * scale, 0.95 * scale, 1);
  live = { f, box, animator: new Animator(f.root, source.animations, meta.clips, state.clip) };
}

function stopPlay() {
  if (!live) return;
  cancelAnimationFrame(live.token);
  live.animator.mixer.stopAllAction();
  glowing.forEach((m) => { m.visible = false; });
  glowing = [];
  live = null;
}

function run() {
  let last = 0;
  const tick = (now) => {
    if (!live) return;
    const dt = last ? Math.min((now - last) / 1000, 0.05) : 0;
    last = now;
    live.animator.update(dt);
    if (state.spin) live.f.spin.rotation.y += dt * 0.6;
    controls.update();
    draw();
    live.token = requestAnimationFrame(tick);
  };
  live.token = requestAnimationFrame(tick);
}

/** Frame by frame at a fixed rate: the same animator, blends and effects as live, independent of the display. */
async function record(w = 1280, h = 720, fps = 30, reel = reelOf()) {
  state.play = true; state.clip = 'idle';
  startPlay();
  cancelAnimationFrame(live.token);
  sizeTo(w, h, 2);
  frame(live.box, PULL);
  const total = reel.reduce((n, [, s]) => n + Math.round(s * fps), 0);
  const progress = window.studio.progress = { frame: 0, total, done: false, error: null };
  try {
    for (const [clip, seconds] of reel) {
      live.animator.request(clip);
      for (let k = 0; k < Math.round(seconds * fps); k++) {
        live.animator.update(1 / fps);
        live.f.spin.rotation.y = YAW + 0.34 * Math.sin((progress.frame / fps) * 0.42);
        draw();
        const out = document.createElement('canvas');
        out.width = w; out.height = h;
        const g = out.getContext('2d');
        g.imageSmoothingQuality = 'high';
        g.drawImage(canvas, 0, 0, w, h);
        // toDataURL, not toBlob: a background tab delays the callback by up to a second
        const png = await (await fetch(out.toDataURL('image/png'))).blob();
        const reply = await fetch(`/shot?name=frame_${String(++progress.frame).padStart(4, '0')}`, { method: 'POST', body: png });
        if (!reply.ok) throw new Error(`frame refused: ${reply.status}`);
      }
    }
    progress.done = true;
  } catch (e) { progress.error = String(e); }
  state.play = false;
  fit();
}

function apply() {
  renderer.toneMapping = TONES[state.tone] || THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1;
  gtao.enabled = state.ao;
  if (state.play) { startPlay(); frame(live.box, PULL); } else { stopPlay(); arrange(); }
  document.querySelectorAll('[data-view]').forEach((b) => b.setAttribute('aria-pressed', String(!state.play && b.dataset.view === state.view)));
  document.querySelector('#clay').setAttribute('aria-pressed', String(state.clay));
  document.querySelector('#ao').setAttribute('aria-pressed', String(state.ao));
  document.querySelector('#play').setAttribute('aria-pressed', String(state.play));
  document.querySelector('#spin').setAttribute('aria-pressed', String(state.spin));
  document.querySelector('#clips').hidden = !state.play;
  draw();
  if (state.play) run();
}

function sizeTo(w, h, ratio) {
  renderer.setPixelRatio(ratio);
  renderer.setSize(w, h, false);
  composer.setPixelRatio(ratio);
  composer.setSize(w, h);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
function fit() {
  sizeTo(canvas.clientWidth || 1280, canvas.clientHeight || 720, Math.min(devicePixelRatio, state.play ? 1.5 : 2));
  apply();
}
function draw() { composer.render(); }

/** Render at w x h (supersampled 2x, scaled down) and hand the PNG to the local server. */
async function save(name, w = 1600, h = 900) {
  state.play = false;
  stopPlay();
  sizeTo(w, h, 2);
  arrange();
  draw();
  const out = document.createElement('canvas');
  out.width = w; out.height = h;
  const g = out.getContext('2d');
  g.imageSmoothingQuality = 'high';
  g.drawImage(canvas, 0, 0, w, h);
  const blobPng = await new Promise((done) => out.toBlob(done, 'image/png'));
  const reply = await fetch(`/shot?name=${encodeURIComponent(name)}`, { method: 'POST', body: blobPng });
  fit();
  return reply.ok ? reply.text() : `error ${reply.status}`;
}

await load();
addEventListener('resize', fit);
document.querySelector('#views').addEventListener('click', (e) => {
  const b = e.target.closest('[data-view]');
  if (b) { state.view = b.dataset.view; state.play = false; fit(); }
});
document.querySelector('#play').onclick = () => { state.play = !state.play; fit(); };
document.querySelector('#spin').onclick = (e) => { state.spin = !state.spin; e.target.setAttribute('aria-pressed', String(state.spin)); };
document.querySelector('#clips').addEventListener('click', (e) => {
  const b = e.target.closest('[data-clip]');
  if (b && live) live.animator.request(b.dataset.clip);
});
document.querySelector('#clay').onclick = () => { state.clay = !state.clay; apply(); };
document.querySelector('#ao').onclick = () => { state.ao = !state.ao; apply(); };
document.querySelector('#tone').value = state.tone;
document.querySelector('#tone').onchange = (e) => { state.tone = e.target.value; apply(); };
fit();
controls.addEventListener('change', draw);
window.studio = {
  set(next) { Object.assign(state, next); apply(); return { ...state }; },
  save,
  record,
  live: () => live,
  progress: null,
  state: () => ({ ...state }),
  rim: rimUniforms,
  lights: { key, rim, scene, gtao, renderer },
  ready: true,
};

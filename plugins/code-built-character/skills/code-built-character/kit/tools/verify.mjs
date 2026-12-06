// Checks every exported character in three.js against what Blender evaluated, and drives the very
// Animator the viewer uses to make sure no transition ever pops.
//   node tools/verify.mjs [id...]      (default: witchdoctor)
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Animator } from '../web/animator.js';
import { solidReport } from './solids.mjs';

globalThis.self = globalThis;
const root = fileURLToPath(new URL('..', import.meta.url));
const ids = process.argv.slice(2).length ? process.argv.slice(2) : ['witchdoctor'];
const failures = [];
const check = (ok, text) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${text}`); if (!ok) failures.push(text); };

/** Node cannot decode the embedded pictures, and geometry and animation do not need them. */
function withoutPictures(buffer) {
  const jsonLength = buffer.readUInt32LE(12);
  const doc = JSON.parse(buffer.subarray(20, 20 + jsonLength).toString('utf8'));
  delete doc.images; delete doc.textures; delete doc.samplers;
  for (const m of doc.materials || []) {
    for (const k of Object.keys(m)) if (k !== 'name') delete m[k];
  }
  delete doc.extensionsUsed; delete doc.extensionsRequired;
  const json = Buffer.from(JSON.stringify(doc).padEnd(Math.ceil(JSON.stringify(doc).length / 4) * 4 + 8, ' '));
  const padded = json.subarray(0, json.length - (json.length % 4));
  const rest = buffer.subarray(20 + jsonLength);
  const out = Buffer.alloc(20 + padded.length + rest.length);
  buffer.copy(out, 0, 0, 12);
  out.writeUInt32LE(out.length, 8);
  out.writeUInt32LE(padded.length, 12);
  out.writeUInt32LE(0x4e4f534a, 16);
  padded.copy(out, 20);
  rest.copy(out, 20 + padded.length);
  return out.buffer.slice(out.byteOffset, out.byteOffset + out.byteLength);
}

for (const id of ids) {
  console.log(`\n=== ${id}`);
  const meta = JSON.parse(fs.readFileSync(`${root}web/assets/${id}.json`));
  const probes = JSON.parse(fs.readFileSync(`${root}work/${id}/probes.json`));
  const truth = JSON.parse(fs.readFileSync(`${root}work/${id}/truth.json`));
  const raw = fs.readFileSync(`${root}work/${id}/truth.bin`);
  const truthPos = new Float32Array(raw.buffer, raw.byteOffset, raw.byteLength / 4);
  const gltf = await new Promise((ok, fail) => new GLTFLoader().parse(withoutPictures(fs.readFileSync(`${root}web/assets/${id}.glb`)), '', ok, fail));

  const meshes = [];
  gltf.scene.traverse((o) => { if (o.isSkinnedMesh) meshes.push(o); });
  const strip = (s) => s.replace(new RegExp(`^${meta.name}_`), '').replace(/_LOD0$/, '').replace(/_\d+$/, '');
  const nameOf = (m) => {
    const known = Object.keys(truth[Object.keys(truth)[0]][0].meshes);
    for (let p = m; p; p = p.parent) if (known.includes(strip(p.name))) return strip(p.name);
    throw new Error(`no truth for mesh ${m.name}`);
  };
  const parts = meshes.map((m) => ({ mesh: m, name: nameOf(m), fx: !/_LOD0/.test(m.name + m.parent.name), vid: m.geometry.attributes._vid }));
  check(parts.every((p) => p.vid), 'every mesh carries its vertex ids');

  let unweighted = 0;
  for (const { mesh } of parts) {
    const w = mesh.geometry.attributes.skinWeight;
    for (let i = 0; i < w.count; i++) if (Math.abs(w.getX(i) + w.getY(i) + w.getZ(i) + w.getW(i) - 1) > 0.02) unweighted++;
  }
  check(unweighted === 0, `skin weights normalised, 4 per vertex at most (bad: ${unweighted})`);

  // 0b. watertightness and orientation of the shipped LOD0 geometry. The first time this ran it found a piece that shipped
  //     inside out (a mirrored frame reverses every triangle): with back-face culling it looked like see-through plastic,
  //     and every light and occlusion term baked on it was computed from the wrong side.
  {
    const budget = meta.open_edge_budget || {};
    const report = {};
    for (const p of parts) if (!p.fx) report[p.name] = solidReport(p.mesh.geometry);
    const inward = [];
    for (const [name, r] of Object.entries(report)) {
      for (const c of r.comps) if (c.tris >= 200 && c.vol < 0) inward.push(`${name} ${c.tris} tris, volume ${c.vol.toExponential(2)} at y ${c.cy.toFixed(2)}`);
    }
    check(inward.length === 0, `every LOD0 piece of 200+ triangles faces outward: signed volume of each welded component is positive${inward.length ? ' (inside out: ' + inward.join('; ') + ')' : ''}`);
    // Open and non-manifold edges are a REPORT, not a gate: most are buried in a host solid (wraps, bands, sleeve ends,
    // iris caps). What stays a FAIL: every piece faces outward (above) and the meshes the character lists in CLOSED_MESHES
    // have no open edge at all.
    const lines = [];
    for (const [name, r] of Object.entries(report)) {
      const a = budget[name];
      lines.push(`${name} ${r.open} open / ${r.nonManifold} non-manifold${a ? ` (budget ${a.open} / ${a.nonManifold})` : ''}`);
    }
    console.log(`     LOD0 open edges (welded at 0.01 mm, report only): ${lines.join('; ')}`);
    for (const name of meta.closed || []) {
      const r = report[name];
      check(!!r && r.open === 0, `${name} LOD0 has no open edge (${r ? r.open : 'no such mesh'} open, ${r ? r.nonManifold : 0} non-manifold edges reported)`);
    }
  }
  const clips = Object.keys(meta.clips);
  check(gltf.animations.length === clips.length, `clips: ${gltf.animations.map((c) => c.name).join(', ')}`);

  let flips = 0, seam = 0;
  for (const clip of gltf.animations) {
    const info = meta.clips[clip.name];
    check(Math.abs(clip.duration - info.duration) < 0.02, `${clip.name}: duration ${clip.duration.toFixed(3)} s`);
    for (const t of clip.tracks) {
      const size = t.getValueSize();
      const q = t.name.endsWith('.quaternion');
      if (q) for (let k = 1; k < t.times.length; k++) {
        let d = 0;
        for (let j = 0; j < 4; j++) d += t.values[k * 4 + j] * t.values[(k - 1) * 4 + j];
        if (d < 0) flips++;
      }
      if (!info.loop) continue;
      if (q) {
        let d = 0;
        for (let j = 0; j < 4; j++) d += t.values[j] * t.values[t.values.length - 4 + j];
        seam = Math.max(seam, 2 * Math.acos(Math.min(1, Math.abs(d))) * 180 / Math.PI);
      } else for (let j = 0; j < size; j++) seam = Math.max(seam, Math.abs(t.values[j] - t.values[t.values.length - size + j]) * 10);
    }
  }
  check(flips === 0, `no quaternion sign flips between keys (found ${flips})`);
  check(seam < 0.5, `loop tracks close (worst seam ${seam.toFixed(3)})`);

  const v = new THREE.Vector3();
  const sizes = parts.map((p) => p.mesh.geometry.attributes.position.count);
  const total = sizes.reduce((s, n) => s + n, 0);
  const bodyOnly = parts.flatMap((p, i) => (p.fx ? [] : [i]));
  function positions(out, which) {
    gltf.scene.updateMatrixWorld(true);
    let o = 0;
    parts.forEach((p, k) => {
      if (which && !which.includes(k)) return;
      p.mesh.skeleton.update();
      for (let i = 0; i < sizes[k]; i++) {
        p.mesh.getVertexPosition(i, v).applyMatrix4(p.mesh.matrixWorld);
        out[o++] = v.x; out[o++] = v.y; out[o++] = v.z;
      }
    });
    return out;
  }

  // 1. fidelity: every sampled Blender frame against three.js, effects included
  const buf = new Float32Array(total * 3);
  for (const [name, rows] of Object.entries(truth)) {
    const mixer = new THREE.AnimationMixer(gltf.scene);
    const action = mixer.clipAction(gltf.animations.find((c) => c.name === name));
    action.setLoop(THREE.LoopOnce); action.clampWhenFinished = true; action.play();
    let worst = 0;
    for (const row of rows) {
      mixer.setTime(row.frame / 30);
      positions(buf);
      let o = 0;
      parts.forEach((p, k) => {
        const [offset] = row.meshes[p.name];
        for (let i = 0; i < sizes[k]; i++, o += 3) {
          const j = (offset + Math.round(p.vid.getX(i))) * 3;
          worst = Math.max(worst, Math.hypot(buf[o] - truthPos[j], buf[o + 1] - truthPos[j + 1], buf[o + 2] - truthPos[j + 2]));
        }
      });
    }
    mixer.stopAllAction(); mixer.uncacheRoot(gltf.scene);
    check(worst < 0.0008, `${name}: Blender ↔ three.js max vertex error ${(worst * 1000).toFixed(3)} mm`);
  }

  // 2. what Blender measured on the authored clips
  for (const [n, p] of Object.entries(probes.clips)) {
    const crossed = Object.entries(p.crossings).map(([k, c]) => `${k} ${c.depth_mm} mm`);
    check(crossed.length === 0, `${n}: no parts passing through each other${crossed.length ? ' (' + crossed.join(', ') + ')' : ''}`);
    if (!(meta.hover > 0)) check(p.floor_mm >= -5, `${n}: nothing sinks into the floor (lowest ${p.floor_mm} mm)`);
    if (p.foot_slide_mm !== undefined) check(p.foot_slide_mm < 1, `${n}: planted feet do not slide (${p.foot_slide_mm} mm)`);
  }

  // 3. transitions, driven by the viewer's own Animator, on the body (effects are born and die by design)
  const n3 = bodyOnly.reduce((s, k) => s + sizes[k], 0) * 3;
  const DT = 1 / 60;
  function perform(script, seconds, from = 0) {
    const animator = new Animator(gltf.scene, gltf.animations, meta.clips);
    let prev = positions(new Float32Array(n3), bodyOnly), cur = new Float32Array(n3);
    let next = 0, max = 0, at = 0, minSum = 1, queued = 0, cut = false;
    const seen = new Set([animator.current]), played = [animator.current];
    animator.onchange = (name) => { played.push(name); if (name === 'deploy') cut = true; };
    for (let f = 0; f * DT < seconds; f++) {
      cut = false;
      while (next < script.length && script[next][0] <= f * DT + 1e-9) if (animator.request(script[next++][1]) === 'queued') queued++;
      animator.update(DT);
      positions(cur, bodyOnly);
      for (const l of animator.layers) seen.add(l.name);
      minSum = Math.min(minSum, animator.layers.reduce((s, l) => s + l.weight, 0));
      if (!cut && f * DT >= from) for (let i = 0; i < n3; i += 3) {
        const d = Math.hypot(cur[i] - prev[i], cur[i + 1] - prev[i + 1], cur[i + 2] - prev[i + 2]);
        if (d > max) { max = d; at = f * DT; }
      }
      [prev, cur] = [cur, prev];
    }
    animator.mixer.stopAllAction(); animator.mixer.uncacheRoot(gltf.scene);
    return { mm: max * 1000, at, minSum, queued, played, seen };
  }
  // how fast each clip moves a vertex between two screen frames when it simply plays alone
  const own = {};
  for (const name of clips) {
    const animator = new Animator(gltf.scene, gltf.animations, meta.clips, name);
    let prev = positions(new Float32Array(n3), bodyOnly), cur = new Float32Array(n3), max = 0;
    for (let t = DT; t < meta.clips[name].duration; t += DT) {
      animator.seek(t);
      positions(cur, bodyOnly);
      for (let i = 0; i < n3; i += 3) max = Math.max(max, Math.hypot(cur[i] - prev[i], cur[i + 1] - prev[i + 1], cur[i + 2] - prev[i + 2]));
      [prev, cur] = [cur, prev];
    }
    animator.mixer.stopAllAction(); animator.mixer.uncacheRoot(gltf.scene);
    own[name] = max * 1000;
  }
  function verdict(title, r) {
    const limit = Math.max(60, ...[...r.seen].map((n) => own[n])) * 1.25;
    check(r.mm <= limit && r.minSum > 0.999, `${title}: fastest vertex ${r.mm.toFixed(0)} mm per screen frame at ${r.at.toFixed(2)} s (the clips alone reach ${(limit / 1.25).toFixed(0)})`);
  }
  for (const n of clips) {
    if (n === 'idle') continue;
    const c = meta.clips[n], hold = c.loop ? 2.0 : c.duration + 0.7;
    const script = [[1.3, n]];
    if (c.loop || c.hold) script.push([1.3 + hold, 'idle']);
    verdict(`idle → ${n} → idle`, perform(script, 1.3 + hold + 0.9));
  }
  if (clips.includes('run')) verdict('walk ↔ stand, quickly', perform([[0.4, 'run'], [0.62, 'idle'], [0.71, 'run'], [1.5, 'idle'], [1.58, 'run'], [2.6, 'idle']], 3.4));
  {
    // a request made inside a committed motion (a clip's `locks` window) waits for it instead of cutting it off
    const committed = clips.find((n) => (meta.clips[n].locks || []).length > 0 && n !== 'death' && n !== 'deploy');
    const other = clips.find((n) => n !== committed && n !== 'idle' && n !== 'death' && n !== 'deploy');
    if (committed && other) {
      const [a, b] = meta.clips[committed].locks[0];
      const r = perform([[0.2, committed], [0.2 + (a + b) / 2, other]], 0.2 + meta.clips[committed].duration + 1.5);
      verdict(`${other} requested inside ${committed}`, r);
      check(r.queued === 1, `a request during a committed motion waits (${r.played.join(' → ')})`);
    }
  }
  if (clips.includes('attack') && clips.includes('hit')) verdict('hit during an attack wind-up', perform([[0.2, 'attack'], [0.4, 'hit']], 3));
  {
    let seed = 7;
    const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    let worst = null;
    for (let round = 0; round < 6; round++) {
      const script = [];
      for (let t = 0.2; t < 9; t += 0.05 + rand() * 0.9) {
        const pool = clips.filter((c) => c !== 'death' && c !== 'deploy');
        script.push([t, pool[Math.floor(rand() * pool.length)]]);
      }
      const r = perform(script, 10);
      if (!worst || r.mm > worst.mm || r.minSum < 0.999) worst = r;
    }
    verdict('random click storm (6 × 10 s)', worst);
  }
  if (clips.includes('death')) {
    // death cannot wait: asked for in the middle of every other motion, nothing may pop on the way down
    const limit = Math.max(60, own.death) * 1.25;
    for (const n of clips) {
      if (n === 'death' || n === 'idle') continue;
      let worst = null;
      for (const part of [0.15, 0.35, 0.55, 0.75, 0.92]) {
        const when = 0.2 + part * meta.clips[n].duration;
        const r = perform([[0.2, n], [when, 'death']], when + meta.clips.death.duration + 0.3, when);
        if (!worst || r.mm > worst.mm || r.minSum < 0.999) worst = { ...r, part };
      }
      check(worst.mm <= limit && worst.minSum > 0.999 && worst.played.at(-1) === 'death',
        `death during ${n}: fastest vertex ${worst.mm.toFixed(0)} mm per screen frame (worst at ${Math.round(worst.part * 100)}% of ${n}; death alone reaches ${own.death.toFixed(0)})`);
    }
  }
  if (clips.includes('deploy') && clips.includes('death')) {
    // spawn and death asked inside one screen frame: death has to leave from the spawn, not from the rest pose
    const solo = new Animator(gltf.scene, gltf.animations, meta.clips, 'deploy');
    solo.seek(0);
    const spawn = positions(new Float32Array(n3), bodyOnly);
    solo.mixer.stopAllAction(); solo.mixer.uncacheRoot(gltf.scene);
    const animator = new Animator(gltf.scene, gltf.animations, meta.clips, 'run');
    animator.update(DT);
    animator.request('deploy'); animator.request('death'); animator.update(DT);
    const shown = positions(new Float32Array(n3), bodyOnly);
    animator.mixer.stopAllAction(); animator.mixer.uncacheRoot(gltf.scene);
    let off = 0;
    for (let i = 0; i < n3; i += 3) off = Math.max(off, Math.hypot(shown[i] - spawn[i], shown[i + 1] - spawn[i + 1], shown[i + 2] - spawn[i + 2]) * 1000);
    check(off < 60, `spawn + death in the same screen frame leaves from the spawn pose (${off.toFixed(0)} mm off it)`);
  }
  const fbx = JSON.parse(fs.readFileSync(`${root}out/${id}/${meta.name}.json`));
  check(fbx.round_trip.worst_vertex_mm < 4, `engine FBX re-imported: worst vertex ${fbx.round_trip.worst_vertex_mm} mm`);
  {
    // LOD1 lives only in the FBX: the build measured its components (same weld, same signed volume) when it made them
    const lod1 = fbx.lod1_solids || {};
    const names = Object.keys(lod1);
    check(names.length > 0, `LOD1 solids measured by the build (${names.join(', ') || 'none'})`);
    const bad = names.flatMap((n) => lod1[n].inward.map((c) => `${n} ${c.tris} tris, volume ${c.volume}`));
    check(bad.length === 0, `every LOD1 piece of 200+ triangles faces outward${bad.length ? ' (inside out: ' + bad.join('; ') + ')' : ''}`);
    console.log(`     LOD1 open edges: ${names.map((n) => `${n} ${lod1[n].open}`).join('; ')}`);
  }
}

console.log(failures.length ? `\n${failures.length} check(s) failed` : '\nall checks passed');
process.exit(failures.length ? 1 : 0);

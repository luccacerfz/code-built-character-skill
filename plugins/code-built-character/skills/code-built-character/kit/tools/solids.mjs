// Watertightness and orientation of a triangle mesh, measured on the shipped geometry.
//   welds vertices that sit within 0.01 mm (the GLB splits them at every UV seam), then reports
//   - open edges (used by exactly one triangle) and non-manifold edges (used by more than two)
//   - every connected component: triangle count, open edges, and its signed volume about its own centroid
//     (negative = the winding and normals point INTO the piece: with back-face culling you see the far wall's inside)
// Used by tools/verify.mjs; also runs alone:  node tools/solids.mjs path/to/model.glb

export function solidReport(geometry) {
  const pos = geometry.attributes.position;
  const index = geometry.index;
  const count = pos.count;
  const ids = new Int32Array(count);
  const seen = new Map();
  const xs = [], ys = [], zs = [];
  for (let i = 0; i < count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    const key = `${Math.round(x * 1e5)},${Math.round(y * 1e5)},${Math.round(z * 1e5)}`;
    let id = seen.get(key);
    if (id === undefined) { id = xs.length; seen.set(key, id); xs.push(x); ys.push(y); zs.push(z); }
    ids[i] = id;
  }
  const nv = xs.length;
  const parent = new Int32Array(nv).map((_, i) => i);
  const find = (a) => { while (parent[a] !== a) { parent[a] = parent[parent[a]]; a = parent[a]; } return a; };
  const tris = [];
  const edges = new Map();
  const bump = (a, b) => { const k = a < b ? a * nv + b : b * nv + a; edges.set(k, (edges.get(k) || 0) + 1); };
  const total = index ? index.count : count;
  for (let t = 0; t < total; t += 3) {
    const a = ids[index ? index.getX(t) : t], b = ids[index ? index.getX(t + 1) : t + 1], c = ids[index ? index.getX(t + 2) : t + 2];
    if (a === b || b === c || a === c) continue;
    tris.push(a, b, c);
    bump(a, b); bump(b, c); bump(c, a);
    parent[find(a)] = find(b); parent[find(b)] = find(c);
  }
  const comps = new Map();
  const of = (v) => {
    const r = find(v);
    let c = comps.get(r);
    if (!c) { c = { tris: 0, open: 0, nonManifold: 0, vol: 0, cx: 0, cy: 0, cz: 0, verts: 0, seen: new Set() }; comps.set(r, c); }
    return c;
  };
  for (let t = 0; t < tris.length; t += 3) {
    const c = of(tris[t]);
    c.tris++;
    for (let k = 0; k < 3; k++) {
      const v = tris[t + k];
      if (!c.seen.has(v)) { c.seen.add(v); c.verts++; c.cx += xs[v]; c.cy += ys[v]; c.cz += zs[v]; }
    }
  }
  let open = 0, nonManifold = 0;
  for (const [k, n] of edges) {
    const a = Math.floor(k / nv);
    if (n === 1) { open++; of(a).open++; } else if (n > 2) { nonManifold++; of(a).nonManifold++; }
  }
  for (const c of comps.values()) { c.cx /= c.verts; c.cy /= c.verts; c.cz /= c.verts; }
  for (let t = 0; t < tris.length; t += 3) {
    const c = of(tris[t]);
    const [a, b, d] = [tris[t], tris[t + 1], tris[t + 2]];
    const ax = xs[a] - c.cx, ay = ys[a] - c.cy, az = zs[a] - c.cz;
    const bx = xs[b] - c.cx, by = ys[b] - c.cy, bz = zs[b] - c.cz;
    const dx = xs[d] - c.cx, dy = ys[d] - c.cy, dz = zs[d] - c.cz;
    c.vol += (ax * (by * dz - bz * dy) + ay * (bz * dx - bx * dz) + az * (bx * dy - by * dx)) / 6;
  }
  return { open, nonManifold, comps: [...comps.values()].map(({ seen: _s, ...c }) => c).sort((p, q) => q.tris - p.tris) };
}

if (process.argv[1] && process.argv[1].endsWith('solids.mjs') && process.argv[2]) {
  const fs = await import('node:fs');
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  globalThis.self = globalThis;
  const buffer = fs.readFileSync(process.argv[2]);
  const jsonLength = buffer.readUInt32LE(12);
  const doc = JSON.parse(buffer.subarray(20, 20 + jsonLength).toString('utf8'));
  delete doc.images; delete doc.textures; delete doc.samplers;
  for (const m of doc.materials || []) for (const k of Object.keys(m)) if (k !== 'name') delete m[k];
  delete doc.extensionsUsed; delete doc.extensionsRequired;
  const text = JSON.stringify(doc);
  const json = Buffer.from(text.padEnd(Math.ceil(text.length / 4) * 4, ' '));
  const rest = buffer.subarray(20 + jsonLength);
  const out = Buffer.alloc(20 + json.length + rest.length);
  buffer.copy(out, 0, 0, 12);
  out.writeUInt32LE(out.length, 8); out.writeUInt32LE(json.length, 12); out.writeUInt32LE(0x4e4f534a, 16);
  json.copy(out, 20); rest.copy(out, 20 + json.length);
  const gltf = await new Promise((ok, fail) => new GLTFLoader().parse(out.buffer.slice(out.byteOffset, out.byteOffset + out.byteLength), '', ok, fail));
  gltf.scene.traverse((o) => {
    if (!o.isSkinnedMesh || !/_LOD\d/.test(o.name)) return;
    const r = solidReport(o.geometry);
    console.log(`${o.name}: ${r.open} open edges, ${r.nonManifold} non-manifold, ${r.comps.length} components`);
    for (const c of r.comps.filter((x) => x.tris >= 200)) {
      console.log(`   ${String(c.tris).padStart(6)} tris  open ${String(c.open).padStart(4)}  vol ${c.vol.toExponential(3)}  centre ${c.cx.toFixed(3)} ${c.cy.toFixed(3)} ${c.cz.toFixed(3)}${c.vol < 0 ? '   NEGATIVE' : ''}`);
    }
  });
}

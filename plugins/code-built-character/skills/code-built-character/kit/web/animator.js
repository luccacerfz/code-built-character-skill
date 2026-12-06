// Plays a character's clips without ever popping. Shared by the viewer and by tools/verify.mjs, so
// what is tested is exactly what the player sees.
//
// three.js crossFadeTo() always fades out from weight 1; interrupting a fade with it snaps the pose.
// Here every transition starts from the weights the clips have *now*, the weights always add up to 1
// (anything less would blend towards the bind pose) and the animator owns every action's clock.
//
// Two clips are special: "deploy" is a spawn (a cut, never a blend) and a "hold" clip (death) stays
// on its last frame until something else is asked for.
import * as THREE from 'three';

const smooth = (u) => u * u * (3 - 2 * u);
const aim = new THREE.Quaternion(), point = new THREE.Vector3();

/** Slerp that does not pick the short way again on every call: b says which way round to go. */
function turn(a, b, u, out) {
  const angle = Math.acos(Math.min(Math.max(a.dot(b), -1), 1));
  const s = Math.sin(angle);
  const wa = s > 1e-4 ? Math.sin((1 - u) * angle) / s : 1 - u, wb = s > 1e-4 ? Math.sin(u * angle) / s : u;
  return out.set(a.x * wa + b.x * wb, a.y * wa + b.y * wb, a.z * wa + b.z * wb, a.w * wa + b.w * wb).normalize();
}

export class Animator {
  constructor(root, clips, meta, first = 'idle') {
    this.root = root;
    this.still = null;         // the pose death leaves from, while it blends in
    this.mixer = new THREE.AnimationMixer(root);
    this.meta = meta;
    this.clips = new Map(clips.map((c) => [c.name, c]));
    this.pool = new Map();
    this.layers = [];          // { name, action, time, weight, from, to }
    this.blend = { t: 0, dur: 0 };
    this.pending = null;
    this.onchange = null;
    this.onevent = null;       // (event name, clip name)
    const layer = this._layer(first);
    layer.weight = layer.from = layer.to = 1;
    this.target = layer;
    this._apply();
  }

  get current() { return this.target.name; }
  get time() { return this.target.time; }
  get duration() { return this.clips.get(this.current).duration; }
  get finished() { return !this.meta[this.current].loop && this.time >= this.duration; }

  /** True while the character is committed to a motion (in the air, mid-spin). */
  locked() {
    const t = this.target.time;
    return !this.finished && (this.meta[this.current].locks || []).some(([a, b]) => t >= a && t < b);
  }

  /** Ask for a clip. Returns 'now', 'queued' or 'ignored'. */
  request(name, fade) {
    if (!this.clips.has(name)) return 'ignored';
    if (name === this.current && (this.meta[name].loop || !this.finished)) {
      this.pending = null;
      return 'ignored';
    }
    if (this.locked() && name !== 'death' && name !== 'deploy') {
      this.pending = name;
      return 'queued';
    }
    this.pending = null;
    return this._switch(name, fade);
  }

  update(dt) {
    this.blend.t = Math.min(this.blend.t + dt, this.blend.dur);
    const before = this.target.time;
    this._advance(dt);
    this._fire(before);
    this._reweigh();
    const info = this.meta[this.current];
    if (this.pending && !this.locked()) {
      const name = this.pending;
      this.pending = null;
      this._switch(name);
    } else if (this.finished && !info.hold) {
      // one-shots end on idle's first frame, so idle restarts from t = 0 behind a short fade
      this._switch('idle', 0.15);
    }
    this._apply();
  }

  /** Jump the active clip to a time, with no blending (scrubbing). */
  seek(t) {
    for (const l of this.layers) if (l !== this.target) l.action.stop();
    this.layers = [this.target];
    Object.assign(this.target, { weight: 1, from: 1, to: 1 });
    this.blend = { t: 0, dur: 0 };
    this.pending = null;
    this.still = null;
    this.target.time = Math.min(Math.max(t, 0), this.duration - (this.meta[this.current].loop ? 1e-4 : 0));
    this._apply();
  }

  /** Metres per second the ground should scroll to keep a planted foot still. */
  groundSpeed() {
    return this.layers.reduce((s, l) => s + l.weight * (this.meta[l.name].speed || 0), 0);
  }

  _fire(before) {
    if (!this.onevent) return;
    const t = this.target.time, wrapped = t < before;
    for (const [event, at] of Object.entries(this.meta[this.current].events || {})) {
      if (wrapped ? at > before || at <= t : at > before && at <= t) this.onevent(event, this.current);
    }
  }

  _layer(name) {
    let slots = this.pool.get(name);
    if (!slots) this.pool.set(name, slots = []);
    const busy = new Set(this.layers.map((l) => l.action));
    let action = slots.find((a) => !busy.has(a));
    if (!action) {
      if (slots.length >= 3) return null;
      // a second copy of the clip lets a one-shot restart while its previous take is still fading out
      action = this.mixer.clipAction(slots.length ? this.clips.get(name).clone() : this.clips.get(name));
      slots.push(action);
    }
    action.reset();
    if (!this.meta[name].loop) { action.setLoop(THREE.LoopOnce, 1); action.clampWhenFinished = true; }
    action.timeScale = 0;
    action.setEffectiveWeight(0).play();
    const layer = { name, action, time: 0, weight: 0, from: 0, to: 0 };
    this.layers.push(layer);
    return layer;
  }

  _switch(name, fade) {
    if (name === 'deploy') {                         // a spawn starts from nothing
      for (const l of this.layers) l.action.stop();
      this.layers = [];
      fade = 0;
    }
    // a loop that is still fading out is simply brought back; a one-shot always starts over
    let next = this.meta[name].loop ? this.layers.find((l) => l.name === name) : null;
    if (!next) next = this._layer(name);
    if (!next) return 'ignored';
    if (fade === undefined) {
      const leaving = this.target ? this.meta[this.current] : null;
      const oneShot = leaving && !leaving.loop && !this.finished;
      fade = this.current === 'death' ? 0.85 : name === 'hit' ? 0.12 : oneShot ? 0.36 : 0.32;     // getting up takes a while
    }
    this.still = null;
    if (name === 'death' && fade > 0) {
      // Death cannot wait for a committed motion. Cross-fading with a clip that is half a turn away from it
      // makes a rotation change sides in the middle of the blend and the pose snaps across. So death leaves
      // from a still photograph of what is on screen, and every rotation keeps the way round it started with.
      this.still = this._photograph(next.name);
      for (const l of this.layers) if (l !== next) l.action.stop();
      this.layers = [next];
      next.weight = 1;
    }
    for (const l of this.layers) { l.from = l.weight; l.to = l === next ? 1 : 0; }
    this.blend = { t: 0, dur: fade };
    this.target = next;
    if (fade === 0) { next.weight = next.from = 1; }
    if (name === 'deploy') this._apply();      // stopping every layer restored the rest pose: write the spawn now
    this.onchange?.(name);
    return 'now';
  }

  _advance(dt) {
    for (const l of this.layers) {
      const d = this.clips.get(l.name).duration;
      if (this.meta[l.name].loop) l.time = (l.time + dt) % d;
      else l.time = Math.min(l.time + dt, d);
    }
  }

  _reweigh() {
    const u = this.blend.dur > 0 ? smooth(this.blend.t / this.blend.dur) : 1;
    for (const l of this.layers) l.weight = l.from + (l.to - l.from) * u;
    if (u >= 1) {
      for (const l of this.layers) if (l !== this.target) l.action.stop();
      this.layers = [this.target];
    }
  }

  _apply() {
    for (const l of this.layers) {
      l.action.setEffectiveWeight(l.weight);
      l.action.time = l.time;
    }
    this.mixer.update(0);
    if (this.still) this._develop();
  }

  /** Every property `name` animates, as it stands on screen now. */
  _photograph(name) {
    return this.clips.get(name).tracks.map((track) => {
      const { nodeName, propertyName } = THREE.PropertyBinding.parseTrackName(track.name);
      const node = THREE.PropertyBinding.findNode(this.root, nodeName);
      return { node, property: propertyName, from: node[propertyName].clone(), way: null, track: track.createInterpolant() };
    });
  }

  /** Blend from the photograph into the running clip, on top of whatever the mixer wrote. */
  _develop() {
    const u = this.blend.dur > 0 ? smooth(Math.min(this.blend.t / this.blend.dur, 1)) : 1;
    for (const p of this.still) {
      const value = p.track.evaluate(this.target.time);
      if (p.property === 'quaternion') {
        aim.fromArray(value);
        if ((p.way || p.from).dot(aim) < 0) aim.set(-aim.x, -aim.y, -aim.z, -aim.w);   // stay on the side we chose
        p.way = (p.way || new THREE.Quaternion()).copy(aim);
        turn(p.from, aim, u, p.node.quaternion);
      } else p.node[p.property].lerpVectors(p.from, point.fromArray(value), u);
    }
    if (u >= 1) this.still = null;
  }
}

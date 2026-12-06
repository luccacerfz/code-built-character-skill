"""Pose-to-pose channels with monotone Hermite easing, per-channel overlap delays, additive pulses,
principle notes, events and lock windows. Characters declare their channels' home values."""
import math

import numpy as np

TAU = 2 * math.pi
FPS = 30


class Clip:
    def __init__(self, name, title, dur, base, delay=None, loop=False, speed=0.0, hold=False):
        self.name, self.title, self.dur, self.loop = name, title, dur, loop
        self.base, self.delay = base, delay or {}
        self.speed = speed              # ground speed of a walk, m/s (the clip itself stays in place)
        self.hold = hold                # a one-shot that stays on its last frame (death)
        self.keys, self.funcs, self.adds = {}, {}, {}
        self.notes = []                 # (t0, t1, principle number, text)
        self.locks = []                 # (t0, t1): committed motion, a player waits before leaving
        self.events = {}                # name -> seconds
        self.fx = []                    # effect cues: (effect, seconds, kwargs)
        self.frames = int(round(dur * FPS)) + 1
        assert abs((self.frames - 1) / FPS - dur) < 1e-6, (name, "duration must be whole frames")

    def k(self, t, mode="auto", **vals):
        for ch, v in vals.items():
            assert ch in self.base, ch
            m = mode
            if isinstance(v, tuple):
                v, m = v
            self.keys.setdefault(ch, []).append((t, v, m))

    def home(self, t, *chs):
        """Key channels back at their home values."""
        for ch in chs:
            self.k(t, "ease", **{ch: self.base[ch]})

    def pulse(self, ch, t, amp, up, hold, down):
        """Additive bump with eased ramps (blinks, twitches, snaps)."""
        assert ch in self.base, ch
        prev = self.adds.get(ch)

        def f(x, t=t, prev=prev):
            y = x
            if self.loop:
                y = t - up + ((x - (t - up)) % self.dur)
            v = 0.0
            if t - up < y <= t:
                u = (y - t + up) / up
                v = amp * u * u * (3 - 2 * u)
            elif t < y <= t + hold:
                v = amp
            elif t + hold < y < t + hold + down:
                u = 1 - (y - t - hold) / down
                v = amp * u * u * (3 - 2 * u)
            return v + (prev(x) if prev else 0.0)
        self.adds[ch] = f

    def wave(self, ch, amp, cycles, phase=0.0):
        """Periodic motion that is zero-offset at t = 0 when phase = 0."""
        assert ch in self.base, ch
        prev = self.adds.get(ch)

        def f(x):
            v = amp * (math.sin(TAU * cycles * x / self.dur + phase) - math.sin(phase))
            return v + (prev(x) if prev else 0.0)
        self.adds[ch] = f

    def lock(self, t0, t1):
        self.locks.append((t0, t1))

    def note(self, t0, t1, n, text):
        self.notes.append((t0, t1, n, text))

    def event(self, name, t):
        self.events[name] = t

    def cue(self, effect, t, **kw):
        self.fx.append((effect, t, kw))

    # ------------------------------------------------------------ evaluation
    def _curve(self, ch):
        ks = sorted(self.keys[ch], key=lambda a: a[0])
        if self.loop:
            assert ks[-1][0] < self.dur, (self.name, ch)
            if len(ks) == 1:
                return ks
            ks = [(t - self.dur, v, m) for t, v, m in ks[-2:]] + ks + \
                 [(t + self.dur, v, m) for t, v, m in ks[:2]]
        else:
            if ks[0][0] > 0:
                ks = [(0.0, self.base[ch], "ease")] + ks
            if ks[-1][0] < self.dur:
                ks = ks + [(self.dur, ks[-1][1], "ease")]
        return ks

    def raw(self, ch, t):
        if self.loop:
            t %= self.dur
        else:
            t = min(max(t, 0.0), self.dur)
        if ch in self.funcs:
            v = self.funcs[ch](t)
        elif ch not in self.keys:
            v = self.base[ch]
        else:
            ks = self._curve(ch)
            if len(ks) == 1:
                v = ks[0][1]
            else:
                i = 0
                while i < len(ks) - 2 and ks[i + 1][0] <= t:
                    i += 1
                (t0, v0, _), (t1, v1, _) = ks[i], ks[i + 1]
                h = t1 - t0
                m0 = _tangents(ks, i)[1]
                m1 = _tangents(ks, i + 1)[0]
                s = min(max((t - t0) / h, 0.0), 1.0)
                v = hermite(v0, v1, h * m0, h * m1, s)
        if ch in self.adds:
            v += self.adds[ch](t)
        return v

    def value(self, ch, t):
        return self.raw(ch, t - self.delay.get(ch, 0.0))


def _tangents(ks, i):
    t, v, mode = ks[i]
    if isinstance(mode, list):           # explicit [in, out]
        return mode[0], mode[1]
    if mode == "ease" or i == 0 or i == len(ks) - 1:
        return 0.0, 0.0
    h0, h1 = t - ks[i - 1][0], ks[i + 1][0] - t
    d0, d1 = (v - ks[i - 1][1]) / h0, (ks[i + 1][1] - v) / h1
    if mode == "flow":
        m = (ks[i + 1][1] - ks[i - 1][1]) / (h0 + h1)
    elif d0 * d1 <= 0:
        m = 0.0
    else:                                # monotone (no unwanted overshoot)
        w0, w1 = 2 * h1 + h0, h1 + 2 * h0
        m = (w0 + w1) / (w0 / d0 + w1 / d1)
    return m, m


def hermite(a, b, ma, mb, s):
    s2, s3 = s * s, s * s * s
    return (2 * s3 - 3 * s2 + 1) * a + (s3 - 2 * s2 + s) * ma + (-2 * s3 + 3 * s2) * b + (s3 - s2) * mb


def ease(s):
    s = min(max(s, 0.0), 1.0)
    return s * s * (3 - 2 * s)


def jelly(channel_values, freq, zeta, gain, loop, fps=FPS):
    """Damped spring excited by the second derivative of a signal (volume wobble after impacts)."""
    z = np.asarray(channel_values, float)
    N = len(z)
    k = np.exp(-0.5 * (np.arange(-3, 4) / 1.2) ** 2)
    k /= k.sum()
    n = N - 1 if loop else N
    zp = np.pad(z[:n], 5, mode="wrap" if loop else "edge")
    zs = np.convolve(zp, k, mode="same")
    dt = 1.0 / fps
    acc = (zs[6:6 + n] - 2 * zs[5:5 + n] + zs[4:4 + n]) / dt ** 2
    w = 2 * math.pi * freq
    x = v = 0.0
    out = np.zeros(n)
    seq = list(range(n)) * (8 if loop else 1)
    for f in seq:
        for _ in range(8):
            a = -w * w * x - 2 * zeta * w * v + gain * acc[f]
            v += a * dt / 8
            x += v * dt / 8
        out[f] = x
    if loop:
        out = np.append(out, out[0])
    else:
        fade = np.clip((N - 1 - np.arange(N)) / (0.35 * fps), 0, 1)
        out *= fade * fade * (3 - 2 * fade)
    return out

"""Big cartoon eyes: eyeball, a pupil that rolls around it and a hinged lid (no morph targets: the game
importer drops blend shapes, so every expression is bones)."""
import math

import numpy as np

from core import Part, TAU, ellipsoid, frame_of, mix, rx, srgb
from rig import one

OPEN = -52.0          # lid axis pitch when the eye is open
TRAVEL = 140.0        # lid travel to fully closed


def cap(c, r, axis, angle, rings=7, seg=22, inner=None):
    """Spherical cap around `axis`, opening half angle in degrees. Returns (verts, faces, angle fraction)."""
    F = frame_of(np.asarray(axis, float), np.array((0.0, 0.0, 1.0)) if abs(axis[2]) < 0.9 else np.array((1.0, 0, 0)))
    a, u, w = F[:, 0], F[:, 1], F[:, 2]
    c = np.asarray(c, float)
    verts, frac, faces = [], [], []

    def shell(radius, flip):
        base = len(verts)
        verts.append(c + a * radius)
        frac.append(0.0)
        for j in range(1, rings + 1):
            th = math.radians(angle) * j / rings
            for i in range(seg):
                ph = TAU * i / seg
                verts.append(c + radius * (a * math.cos(th) + math.sin(th) * (u * math.cos(ph) + w * math.sin(ph))))
                frac.append(j / rings)
        for i in range(seg):
            q = [base, base + 1 + i, base + 1 + (i + 1) % seg]
            faces.append(q[::-1] if flip else q)
        for j in range(rings - 1):
            for i in range(seg):
                p, q_ = base + 1 + j * seg + i, base + 1 + j * seg + (i + 1) % seg
                q = [p, p + seg, q_ + seg, q_]
                faces.append(q[::-1] if flip else q)

    shell(r, False)
    if inner:
        shell(inner, True)
        outer_rim = 1 + (rings - 1) * seg
        inner_rim = (1 + rings * seg) + 1 + (rings - 1) * seg
        for i in range(seg):
            faces.append([outer_rim + i, inner_rim + i, inner_rim + (i + 1) % seg, outer_rim + (i + 1) % seg])
    return np.array(verts), faces, np.array(frac)


def eye_bones(side, center, parent):
    return [one("pupil" + side, tuple(center), parent, up=0.05), one("lid" + side, tuple(center), parent, up=0.06)]


def eye_parts(side, center, r, parent, iris, iris_dark, lid, lid_edge, look=(0.0, -1.0, 0.0), group="eyes",
              sclera="#FFF7E8", iris_angle=33.0, pupil_angle=18.0, glint=(0.30, 0.36, 0.13)):
    c = np.asarray(center, float)
    look = np.asarray(look, float) / np.linalg.norm(look)
    out = []
    v, f = ellipsoid(c, (r, r, r), 22, 16)
    shade = np.clip((v[:, 2] - c[2]) / r * 0.5 + 0.5, 0, 1)
    out.append(Part(v, f, mix(srgb("#D9C9C0"), srgb(sclera), shade), parent, group=group))
    v, f, t = cap(c, r * 1.016, look, iris_angle)
    col = mix(srgb(iris), srgb(iris_dark), np.clip((t - 0.55) / 0.45, 0, 1))
    out.append(Part(v, f, col, "pupil" + side, group=group, glow=0.18))
    v, f, t = cap(c, r * 1.034, look, pupil_angle, rings=4)
    out.append(Part(v, f, srgb("#100B10"), "pupil" + side, group=group))
    d = look + np.array((glint[0], 0.0, glint[1]))
    d /= np.linalg.norm(d)                             # it must stay under the lid's shell (outer radius 1.17 r)
    v, f = ellipsoid(c + d * r * 1.045, (r * glint[2],) * 3, 10, 8)
    out.append(Part(v, f, srgb("#FFFFFF"), parent, group=group, glow=0.75))
    axis = rx(OPEN) @ np.array((0.0, 0.0, 1.0))
    v, f, t = cap(c, r * 1.17, axis, 88.0, rings=8, seg=26, inner=r * 1.075)
    col = np.where((t > 0.86)[:, None], srgb(lid_edge), srgb(lid))
    out.append(Part(v, f, col, "lid" + side, group="lids"))
    return out


def pose_eye(p, side, closed, look_w=0.0, look_p=0.0, tilt=0.0, wide=0.0):
    """closed 0..1, look in degrees (yaw + = character's left, pitch + = down), tilt rolls the lid
    (angry / sad), wide pulls it further back."""
    p.mat("lid" + side, rx(OPEN * 0.0))
    p.rot("lid" + side, r=tilt)
    p.rot("lid" + side, p=TRAVEL * min(max(closed, 0.0), 1.0) - 22.0 * wide)
    p.rot("pupil" + side, p=look_p, w=look_w)

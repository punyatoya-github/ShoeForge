"""2D curve maths (numpy): Catmull-Rom splines, point-in-polygon, polygon offset."""
import numpy as np


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def catmull_rom(pts, closed=False, n=12):
    """Sample a Catmull-Rom spline through control points. Closed splines do not repeat the first point."""
    P = np.asarray(pts, float)
    m = len(P)
    if m < 2:
        return P
    if closed:
        ext, segs = np.vstack([P[-1], P, P[0], P[1]]), m
    else:
        ext, segs = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]), m - 1
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = []
    for i in range(segs):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        out.append(.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                         + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out = np.vstack(out)
    return out if closed else np.vstack([out, P[-1]])


def point_in_poly(points, poly):
    """Even-odd test. points (n,2), poly (m,2) -> bool (n,)."""
    pts, poly = np.asarray(points, float), np.asarray(poly, float)
    x, y = pts[:, 0], pts[:, 1]
    inside = np.zeros(len(pts), bool)
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        cross = (y1 > y) != (y2 > y)
        xin = (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1
        inside ^= cross & (x < xin)
    return inside


def offset_polygon(poly, d):
    """Grow (d>0) or shrink a closed polygon along averaged vertex normals."""
    P = np.asarray(poly, float)
    e = np.roll(P, -1, 0) - P
    nrm = np.stack([e[:, 1], -e[:, 0]], 1)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    area = .5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    if area < 0:
        nrm = -nrm
    vn = nrm + np.roll(nrm, 1, 0)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    return P + d * vn

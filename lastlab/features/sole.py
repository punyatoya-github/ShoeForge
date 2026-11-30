"""Sole generator: a slab under the last footprint (top follows the last's bottom surface), with a
patterned outsole on its underside. Pure numpy, returns (Mesh, per-face RGB)."""
import numpy as np
from PySide6 import QtGui as G

from lastlab.core.curves import smoothstep
from lastlab.core.mesh import Mesh
from lastlab.features.outsole_patterns import height


def _rgb(h):
    c = G.QColor(h)
    return np.array([c.red(), c.green(), c.blue()], np.uint8)


def envelope(mesh, nb=80):
    """Plan-view z extents of the lower half of the last, per x bin."""
    v, n = mesh.v, mesh.vertex_normals()
    lo, hi = mesh.bbox
    e = np.linspace(lo[0], hi[0], nb + 1)
    xc = (e[:-1] + e[1:]) / 2
    ix = np.clip(np.digitize(v[:, 0], e) - 1, 0, nb - 1)
    low = n[:, 1] < .3
    if not low.any():
        low[:] = True
    zmn, zmx = np.full(nb, np.inf), np.full(nb, -np.inf)
    np.minimum.at(zmn, ix[low], v[low, 2])
    np.maximum.at(zmx, ix[low], v[low, 2])
    ok = np.isfinite(zmn)
    zmn, zmx = np.interp(xc, xc[ok], zmn[ok]), np.interp(xc, xc[ok], zmx[ok])
    k = np.ones(3) / 3
    sm = lambda a: np.convolve(np.pad(a, 1, mode='edge'), k, 'valid')
    return xc, sm(zmn), sm(zmx)


def bottom_raster(mesh, gx=90, gz=40):
    """Height of the last's underside on a regular (x, z) grid."""
    v, n = mesh.v, mesh.vertex_normals()
    lo, hi = mesh.bbox
    sel = n[:, 1] < -.3
    if not sel.any():
        sel[:] = True
    ix = np.clip(np.rint((v[:, 0] - lo[0]) / (hi[0] - lo[0]) * (gx - 1)).astype(int), 0, gx - 1)
    iz = np.clip(np.rint((v[:, 2] - lo[2]) / (hi[2] - lo[2]) * (gz - 1)).astype(int), 0, gz - 1)
    A = np.full((gx, gz), np.inf)
    np.minimum.at(A, (ix[sel], iz[sel]), v[sel, 1])
    M = np.isfinite(A)
    for _ in range(300):  # fill empty cells from neighbours
        if M.all():
            break
        P, Q = np.pad(np.where(M, A, 0), 1), np.pad(M.astype(float), 1)
        s = P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]
        c = Q[:-2, 1:-1] + Q[2:, 1:-1] + Q[1:-1, :-2] + Q[1:-1, 2:]
        new = (~M) & (c > 0)
        A = np.where(new, s / np.maximum(c, 1), A)
        M |= new
    A[~M] = v[:, 1].min()
    for _ in range(8):  # smooth so the sole's top edge is not wavy
        P = np.pad(A, 1, mode='edge')
        A = (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:] + 4 * A) / 8
    return A, lo, hi


def sample(R, X, Z):
    A, lo, hi = R
    gx, gz = A.shape
    fx = np.clip((X - lo[0]) / (hi[0] - lo[0]) * (gx - 1), 0, gx - 1)
    fz = np.clip((Z - lo[2]) / (hi[2] - lo[2]) * (gz - 1), 0, gz - 1)
    i0, j0 = np.minimum(fx.astype(int), gx - 2), np.minimum(fz.astype(int), gz - 2)
    tx, tz = fx - i0, fz - j0
    return (A[i0, j0] * (1 - tx) * (1 - tz) + A[i0 + 1, j0] * tx * (1 - tz)
            + A[i0, j0 + 1] * (1 - tx) * tz + A[i0 + 1, j0 + 1] * tx * tz)


def build(mesh, p):
    lo, hi = mesh.bbox
    L, m = float(hi[0] - lo[0]), float(p['margin'])
    xc, zmn, zmx = envelope(mesh)
    R = bottom_raster(mesh)
    patterned = p['heel']['kind'] != 'none' or p['fore']['kind'] != 'none'
    NX, NZ = (240, 84) if patterned else (80, 30)
    xs, u = np.linspace(lo[0] - m, hi[0] + m, NX), np.linspace(0, 1, NZ)
    xcl = np.clip(xs, xc[0], xc[-1])
    zlo, zhi = np.interp(xcl, xc, zmn) - m, np.interp(xcl, xc, zmx) + m
    beyond = np.clip(np.maximum(lo[0] - xs, xs - hi[0]), 0, None)
    f = np.sqrt(np.clip(1 - (beyond / max(m, 1e-6)) ** 2, 0, 1))  # rounded heel / toe ends
    half = (zhi - zlo) / 2 * f
    zmid = (zlo + zhi) / 2
    Z = (zmid - half)[:, None] + (2 * half)[:, None] * u[None, :]
    X = np.repeat(xs[:, None], NZ, 1)
    yb = sample(R, X, Z)
    t = np.clip((xs - lo[0]) / L, 0, 1)
    s = smoothstep(.1, .65, t)
    th = (p['thickHeel'] * (1 - s) + p['thickFore'] * s)[:, None]
    hz = X < lo[0] + L * p['split']
    Hp = np.where(hz, height(p['heel']['kind'], X, Z, p['heel']['pitch'], p['heel']['groove']),
                  height(p['fore']['kind'], X, Z, p['fore']['pitch'], p['fore']['groove']))
    depth = np.where(hz, p['heel']['depth'], p['fore']['depth'])
    dist = np.minimum(np.minimum(u, 1 - u)[None, :] * (2 * half)[:, None], np.minimum(X - xs[0], xs[-1] - X))
    H = 1 - smoothstep(p['border'], p['border'] + 2.5, dist) * (1 - Hp)  # flat rim around the tread
    ybot = yb - th - depth * (1 - H)
    top = np.stack([X, yb, Z], -1).reshape(-1, 3)
    bot = np.stack([X, ybot, Z], -1).reshape(-1, 3)
    off = NX * NZ
    I, J = np.meshgrid(np.arange(NX - 1), np.arange(NZ - 1), indexing='ij')
    a = (I * NZ + J).ravel()
    b, c, d = a + NZ, a + NZ + 1, a + 1
    F_top = np.concatenate([np.stack([a, c, b], 1), np.stack([a, d, c], 1)])
    F_bot = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]) + off
    ar, aj = np.arange(NX - 1), np.arange(NZ - 1)

    def wall(t0, t1, flip):
        b0, b1 = t0 + off, t1 + off
        return np.concatenate([np.stack([t0, b1, t1], 1), np.stack([t0, b0, b1], 1)] if flip
                              else [np.stack([t0, t1, b1], 1), np.stack([t0, b1, b0], 1)])
    walls = np.concatenate([wall(ar * NZ, (ar + 1) * NZ, False), wall(ar * NZ + NZ - 1, (ar + 1) * NZ + NZ - 1, True),
                            wall(aj, aj + 1, True), wall((NX - 1) * NZ + aj, (NX - 1) * NZ + aj + 1, False)])
    F = np.concatenate([F_top, F_bot, walls])
    body, tread = _rgb(p['body']), _rgb(p['tread'])
    col = np.vstack([np.tile(body, (len(F_top), 1)), np.tile(tread, (len(F_bot), 1)), np.tile(body, (len(walls), 1))])
    return Mesh(np.vstack([top, bot]), F).oriented(), col.astype(np.uint8)

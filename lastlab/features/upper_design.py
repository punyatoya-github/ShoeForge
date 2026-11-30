"""UPPER DESIGN: a real mesh shell offset from the last surface. The base shell is cut by a sole margin (feather)
and a collar opening; panels (closed curves, see panels.py) are layered on top with their own colour and lift;
panel outlines and open style curves are projected onto the surface as stitch lines."""
from functools import partial

import numpy as np
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from lastlab.core import ui
from lastlab.core.curves import catmull_rom, point_in_poly
from lastlab.core.mesh import Mesh
from lastlab.core.store import default_shapes

STYLES = {'sneaker': dict(collar=.72, throat=.3), 'derby': dict(collar=.78, throat=.34),
          'boot': dict(collar=.85, throat=.22), 'pump': dict(collar=.6, throat=.52)}
MATS = ['leather', 'suede', 'patent', 'mesh']


def rgb(hexcol):
    c = G.QColor(hexcol)
    return np.array([c.red(), c.green(), c.blue()], np.uint8)


def project(pts2d, v, n, lo, size, u, side, lift):
    """Project 2D pattern points (normalised side view) onto the surface of side +1/-1 (lateral/medial).
    Returns a list of polylines (runs of valid samples, outside-surface or cut-away samples dropped)."""
    runs, cur = [], []
    r2 = (.03 * size[0]) ** 2
    for nx, ny in pts2d:
        x = lo[0] + (1 - nx if u['flip'] else nx) * size[0]
        y = lo[1] + ny * size[1]
        d2 = (v[:, 0] - x) ** 2 + (v[:, 1] - y) ** 2
        cand = np.where(d2 < r2)[0]
        ok = len(cand) > 0
        if ok:
            i = cand[np.argmax(side * v[cand, 2])]
            ok = n[i, 1] >= -(1 - u['margin']) and not (nx < u['throat'] and ny > u['collar'])
        if ok:
            cur.append(v[i] + n[i] * (u['thick'] + lift + .25))
        elif cur:
            runs.append(np.array(cur))
            cur = []
    if cur:
        runs.append(np.array(cur))
    return [r for r in runs if len(r) >= 2]


def build(mesh, u, max_faces=60000):
    """Return (shell Mesh, per-face RGB, stitch polylines); (None, None, []) if nothing remains."""
    v, f = mesh.v, mesh.f
    if len(f) < max_faces:  # one linear subdivision gives smoother cut lines
        import pyvista as pv
        pd = pv.PolyData(v, np.hstack([np.full((len(f), 1), 3), f]).ravel()).subdivide(1, subfilter='linear')
        v, f = np.asarray(pd.points, float), pd.faces.reshape(-1, 4)[:, 1:]
    n = Mesh(v, f).vertex_normals()
    lo, hi = mesh.bbox
    size = hi - lo
    q = (v[f].mean(1) - lo) / size
    nx = 1 - q[:, 0] if u['flip'] else q[:, 0]
    ny = q[:, 1]
    fny = n[f][:, :, 1].mean(1)
    cut = ~(fny < -(1 - u['margin'])) & ~((nx < u['throat']) & (ny > u['collar']))
    if not cut.any():
        return None, None, []
    layers = [(v + n * u['thick'], f[cut], np.tile(rgb(u['c1']), (cut.sum(), 1)))]
    stitches = []
    for sh in u['shapes']:
        if not sh.get('visible', True) or len(sh['pts']) < 2:
            continue
        panel = sh['kind'] == 'panel'
        curve = catmull_rom(sh['pts'], panel, 12)
        if panel and len(sh['pts']) >= 3:
            inside = point_in_poly(np.c_[nx, ny], curve) & cut
            if inside.any():
                layers.append((v + n * (u['thick'] + sh['lift']), f[inside], np.tile(rgb(sh['color']), (inside.sum(), 1))))
        if (panel and sh.get('stitch')) or not panel:
            for side in (1, -1):
                stitches += project(curve, v, n, lo, size, u, side, sh['lift'] if panel else 0)
    V, F, Cc, off = [], [], [], 0
    for lv, lf, lc in layers:
        V.append(lv)
        F.append(lf + off)
        Cc.append(lc)
        off += len(lv)
    return Mesh(np.vstack(V), np.vstack(F)), np.vstack(Cc).astype(np.uint8), stitches


class UpperDesign:
    def __init__(self, ctx):
        self.ctx = ctx
        self.panel = W.QWidget()
        self.box = W.QVBoxLayout(self.panel)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.timer = C.QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.rebuild)
        ctx.bus.on('geometry:changed', lambda _=None: self.timer.start(10))
        ctx.bus.on('shapes:changed', lambda _=None: self.timer.start(40))
        ctx.bus.on('project:changed', self.render)

    def u(self):
        return self.ctx.store.cur()['upper']

    def set(self, k, val):
        self.u()[k] = val
        self.ctx.store.save()
        self.timer.start(40)

    def style(self, name):
        self.u().update(style=name, shapes=default_shapes(name), **STYLES[name])  # presets replace the pattern shapes
        self.ctx.store.save()
        self.ctx.bus.emit('shapes:reset')
        C.QTimer.singleShot(0, self.render)  # rebuild controls after the combo box finishes its signal
        self.timer.start(10)

    def render(self, _=None):
        u, b, s = self.u(), self.box, self.set
        ui.clear(b)
        ui.check(b, 'Show upper', u['on'], partial(s, 'on'))
        ui.select(b, 'Style preset', [(k, k.title()) for k in STYLES], u['style'], self.style)
        ui.select(b, 'Material', [(k, k.title()) for k in MATS], u['mat'], partial(s, 'mat'))
        for k, label, lo, hi, st, unit in [('thick', 'Thickness', .5, 6, .1, ' mm'), ('margin', 'Sole margin (feather)', 0, .9, .01, ''),
                                           ('collar', 'Collar height', .4, 1, .01, ''), ('throat', 'Throat length', 0, .6, .01, '')]:
            ui.slider(b, label, lo, hi, st, u[k], partial(s, k), unit)
        ui.check(b, 'Flip heel/toe (for imports)', u['flip'], partial(s, 'flip'))
        ui.check(b, 'Hide last (upper only)', u['hideLast'], partial(s, 'hideLast'))
        ui.color(b, 'Base colour', u['c1'], partial(s, 'c1'))
        b.addWidget(W.QLabel('Panels and curves are edited in the Pattern editor (bottom dock).'))

    def rebuild(self):
        v, p = self.ctx.viewer, self.ctx.store.cur()
        if v.last_mesh is None or not p:
            return
        u = p['upper']
        shell, colors, stitches = build(v.last_mesh, u) if u['on'] else (None, None, [])
        v.set_upper(shell, colors, u['mat'], u['on'], u['hideLast'])
        v.set_stitches(stitches if u['on'] else [])

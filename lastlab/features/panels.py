"""PANELS & CURVES: shape list + properties + the 2D pattern editor. Shapes live in project['upper']['shapes'];
changes are announced with `shapes:changed` and consumed by upper_design."""
from functools import partial

import numpy as np
from PySide6 import QtCore as C, QtWidgets as W

from lastlab.core import ui
from lastlab.core.store import shape
from lastlab.features.curve_editor import CurveEditor


def silhouette(mesh, nb=50):
    """Side-view outline of the last in normalised coordinates + aspect (height / length)."""
    lo, hi = mesh.bbox
    q = (mesh.v - lo) / (hi - lo)
    ix = np.clip((q[:, 0] * nb).astype(int), 0, nb - 1)
    ymn, ymx = np.full(nb, np.inf), np.full(nb, -np.inf)
    np.minimum.at(ymn, ix, q[:, 1])
    np.maximum.at(ymx, ix, q[:, 1])
    ok = np.isfinite(ymn)
    xc = (np.arange(nb) + .5) / nb
    top = np.c_[xc[ok], ymx[ok]]
    bot = np.c_[xc[ok], ymn[ok]][::-1]
    return np.vstack([top, bot]), float((hi[1] - lo[1]) / (hi[0] - lo[0]))


class Panels:
    def __init__(self, ctx):
        self.ctx = ctx
        self.sel = None
        self.panel = W.QWidget()
        h = W.QHBoxLayout(self.panel)
        left = W.QWidget()
        left.setFixedWidth(270)
        lv = W.QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.list = W.QListWidget()
        self.list.setMaximumHeight(110)
        lv.addWidget(self.list)
        row = W.QHBoxLayout()
        for text, fn in (('+ Panel', lambda: self.add('panel')), ('+ Curve', lambda: self.add('curve')), ('Delete', self.delete)):
            b = W.QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        lv.addLayout(row)
        self.props = W.QVBoxLayout()
        lv.addLayout(self.props)
        hint = W.QLabel('Drag points · double-click: add point · right-click a point: delete')
        hint.setWordWrap(True)
        lv.addWidget(hint)
        lv.addStretch()
        self.view = CurveEditor()
        h.addWidget(left)
        h.addWidget(self.view, 1)
        self.list.itemClicked.connect(lambda it: self.select(it.data(C.Qt.UserRole)))
        self.view.picked.connect(self.select)
        self.view.changed.connect(self.touch)
        ctx.bus.on('project:changed', self.render)
        ctx.bus.on('shapes:reset', self.render)
        ctx.bus.on('geometry:changed', self.outline)

    def shapes(self):
        return self.ctx.store.cur()['upper']['shapes']

    def current(self):
        return next((s for s in self.shapes() if s['id'] == self.sel), None)

    def outline(self, mesh):
        self.view.set_outline(*silhouette(mesh))

    def touch(self):
        self.ctx.store.save()
        self.ctx.bus.emit('shapes:changed')

    def add(self, kind):
        n = len(self.shapes()) + 1
        sh = (shape(f'Panel {n}', [(.4, .3), (.6, .3), (.62, .6), (.42, .62)], '#6a8caf') if kind == 'panel'
              else shape(f'Curve {n}', [(.3, .4), (.5, .58), (.7, .42)], '#222222', kind='curve'))
        self.shapes().append(sh)
        self.sel = sh['id']
        self.render()
        self.touch()

    def delete(self):
        sh = self.current()
        if sh:
            self.shapes().remove(sh)
            self.sel = None
            self.render()
            self.touch()

    def select(self, sid):
        self.sel = sid
        self.render()

    def render(self, _=None):
        shapes = self.shapes()
        if not any(s['id'] == self.sel for s in shapes):
            self.sel = shapes[0]['id'] if shapes else None
        self.list.blockSignals(True)
        self.list.clear()
        for s in shapes:
            it = W.QListWidgetItem(('▭ ' if s['kind'] == 'panel' else '∿ ') + s['name'])
            it.setData(C.Qt.UserRole, s['id'])
            self.list.addItem(it)
            if s['id'] == self.sel:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        ui.clear(self.props)
        sh = self.current()
        if sh:
            name = W.QLineEdit(sh['name'])
            name.editingFinished.connect(lambda: self.rename(name.text()))
            self.props.addWidget(name)
            ui.color(self.props, 'Colour', sh['color'], partial(self.set, 'color'))
            if sh['kind'] == 'panel':
                ui.slider(self.props, 'Layer lift', 0, 3, .1, sh['lift'], partial(self.set, 'lift'), ' mm')
                ui.check(self.props, 'Stitch outline', sh['stitch'], partial(self.set, 'stitch'))
            ui.check(self.props, 'Visible', sh.get('visible', True), partial(self.set, 'visible'))
        self.view.set_shapes(shapes, self.sel)

    def rename(self, text):
        sh = self.current()
        if sh and text.strip():
            sh['name'] = text.strip()
            self.touch()
            self.render()

    def set(self, k, val):
        sh = self.current()
        if sh:
            sh[k] = val
            self.touch()
            self.view.set_shapes(self.shapes(), self.sel)

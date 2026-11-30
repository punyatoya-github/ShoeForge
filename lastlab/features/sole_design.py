"""SOLE DESIGN: sole thickness profile, rim, colours and outsole tread patterns per zone (heel / forefoot)."""
from functools import partial

from PySide6 import QtCore as C, QtWidgets as W

from lastlab.core import ui
from lastlab.features import sole
from lastlab.features.outsole_patterns import PATTERNS


class SoleDesign:
    def __init__(self, ctx):
        self.ctx = ctx
        self.panel = W.QWidget()
        self.box = W.QVBoxLayout(self.panel)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.timer = C.QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.rebuild)
        ctx.bus.on('geometry:changed', lambda _=None: self.timer.start(30))
        ctx.bus.on('project:changed', self.render)

    def s(self):
        return self.ctx.store.cur()['sole']

    def set(self, k, val, zone=None):
        (self.s()[zone] if zone else self.s())[k] = val
        self.ctx.store.save()
        self.timer.start(60)

    def render(self, _=None):
        s, b = self.s(), self.box
        ui.clear(b)
        ui.check(b, 'Show sole', s['on'], partial(self.set, 'on'))
        for k, label, lo, hi, st, unit in [('thickHeel', 'Heel thickness', 5, 50, 1, ' mm'), ('thickFore', 'Forefoot thickness', 4, 35, 1, ' mm'),
                                           ('margin', 'Overhang beyond last', 0, 8, .5, ' mm'), ('border', 'Flat rim width', 0, 15, .5, ' mm'),
                                           ('split', 'Heel / forefoot split', .2, .7, .01, '')]:
            ui.slider(b, label, lo, hi, st, s[k], partial(self.set, k), unit)
        for zone, title in (('heel', 'Heel zone tread'), ('fore', 'Forefoot zone tread')):
            b.addWidget(W.QLabel(f'<b>{title}</b>'))
            z = s[zone]
            ui.select(b, 'Pattern', [(k, k.title()) for k in PATTERNS], z['kind'], partial(self.set, 'kind', zone=zone))
            ui.slider(b, 'Depth', .5, 5, .1, z['depth'], partial(self.set, 'depth', zone=zone), ' mm')
            ui.slider(b, 'Pitch', 5, 16, .5, z['pitch'], partial(self.set, 'pitch', zone=zone), ' mm')
            ui.slider(b, 'Groove width', .1, .6, .01, z['groove'], partial(self.set, 'groove', zone=zone))
        ui.color(b, 'Sole colour', s['body'], partial(self.set, 'body'))
        ui.color(b, 'Tread colour', s['tread'], partial(self.set, 'tread'))

    def rebuild(self):
        v, p = self.ctx.viewer, self.ctx.store.cur()
        if v.last_mesh is None or not p:
            return
        if p['sole']['on']:
            mesh, colors = sole.build(v.last_mesh, p['sole'])
            v.set_sole(mesh, colors)
        else:
            v.set_sole(None)

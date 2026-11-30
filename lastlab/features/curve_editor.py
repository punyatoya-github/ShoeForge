"""2D side-view pattern editor: drag control points of spline panels (closed) and style curves (open).
Coordinates are normalised to the last's side-view bounding box (x: heel->toe, y: sole->top)."""
import numpy as np
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from lastlab.core.curves import catmull_rom, point_in_poly

WIDTH = 560.0


class CurveEditor(W.QGraphicsView):
    changed = C.Signal()
    picked = C.Signal(str)

    def __init__(self):
        scene = W.QGraphicsScene()
        super().__init__(scene)
        self._scene = scene  # keep a Python reference (otherwise Qt's scene is garbage-collected)
        self.setRenderHint(G.QPainter.Antialiasing)
        self.setMinimumHeight(190)
        self.setBackgroundBrush(G.QColor('#f4f2ee'))
        self.shapes, self.sel, self.sil, self.aspect, self.drag = [], None, None, .4, None

    # coordinate helpers
    @property
    def H(self):
        return WIDTH * self.aspect

    def P(self, p):
        return C.QPointF(p[0] * WIDTH, (1 - p[1]) * self.H)

    def N(self, q):
        return [float(np.clip(q.x() / WIDTH, -.3, 1.3)), float(np.clip(1 - q.y() / self.H, -.3, 1.3))]

    def set_outline(self, sil, aspect):
        self.sil, self.aspect = sil, aspect
        self.redraw()

    def set_shapes(self, shapes, sel):
        self.shapes, self.sel = shapes, sel
        self.redraw()

    def current(self):
        return next((s for s in self.shapes if s['id'] == self.sel), None)

    def path(self, sh):
        pts = catmull_rom(sh['pts'], sh['kind'] == 'panel', 12)
        pp = G.QPainterPath(self.P(pts[0]))
        for q in pts[1:]:
            pp.lineTo(self.P(q))
        if sh['kind'] == 'panel':
            pp.closeSubpath()
        return pp

    def redraw(self):
        sc = self.scene()
        sc.clear()
        sc.setSceneRect(-30, -30, WIDTH + 60, self.H + 60)
        sc.addRect(0, 0, WIDTH, self.H, G.QPen(G.QColor('#bbb'), 1, C.Qt.DashLine))
        if self.sil is not None:
            sc.addPolygon(G.QPolygonF([self.P(p) for p in self.sil]), G.QPen(G.QColor('#999')), G.QBrush(G.QColor(202, 164, 124, 70)))
        for sh in self.shapes:
            if len(sh['pts']) < 2:
                continue
            col, on = G.QColor(sh['color']), sh['id'] == self.sel
            pen = G.QPen(col.darker(160), 2.5 if on else 1.2)
            if not sh.get('visible', True):
                pen.setStyle(C.Qt.DotLine)
            fill = G.QColor(col)
            fill.setAlpha(110 if sh.get('visible', True) else 25)
            sc.addPath(self.path(sh), pen, G.QBrush(fill) if sh['kind'] == 'panel' else G.QBrush())
        cur = self.current()
        if cur:
            for p in cur['pts']:
                q = self.P(p)
                sc.addEllipse(q.x() - 5, q.y() - 5, 10, 10, G.QPen(G.QColor('#222'), 1.5), G.QBrush(G.QColor('white')))
        self.fitInView(sc.sceneRect(), C.Qt.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fitInView(self.scene().sceneRect(), C.Qt.KeepAspectRatio)

    # interaction
    def _thr(self):
        return 9 / max(self.transform().m11(), 1e-6)

    def _handle(self, sp):
        cur = self.current()
        if cur:
            for i, p in enumerate(cur['pts']):
                q = self.P(p)
                if np.hypot(q.x() - sp.x(), q.y() - sp.y()) < self._thr():
                    return i
        return None

    def mousePressEvent(self, e):
        sp = self.mapToScene(e.position().toPoint())
        cur, h = self.current(), None
        h = self._handle(sp)
        if e.button() == C.Qt.RightButton:
            if h is not None and len(cur['pts']) > (3 if cur['kind'] == 'panel' else 2):
                del cur['pts'][h]
                self.redraw()
                self.changed.emit()
            return
        if h is not None:
            self.drag = h
            return
        n = np.array([self.N(sp)])
        for sh in reversed(self.shapes):  # topmost first
            if len(sh['pts']) < 2:
                continue
            c = catmull_rom(sh['pts'], sh['kind'] == 'panel', 12)
            hit = point_in_poly(n, c)[0] if sh['kind'] == 'panel' and len(sh['pts']) >= 3 else \
                np.min(np.hypot(*(np.array([self.P(p).x() for p in c]) - sp.x(),
                                  np.array([self.P(p).y() for p in c]) - sp.y()))) < self._thr()
            if hit:
                self.picked.emit(sh['id'])
                return

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.current()['pts'][self.drag] = self.N(self.mapToScene(e.position().toPoint()))
            self.redraw()
            self.changed.emit()

    def mouseReleaseEvent(self, e):
        self.drag = None

    def mouseDoubleClickEvent(self, e):
        cur = self.current()
        if not cur:
            return
        sp = self.mapToScene(e.position().toPoint())
        pts = np.array([[self.P(p).x(), self.P(p).y()] for p in cur['pts']])
        m = len(pts)
        best, at = 1e18, m
        for i in range(m if cur['kind'] == 'panel' else m - 1):
            a, b = pts[i], pts[(i + 1) % m]
            ab = b - a
            t = np.clip(np.dot([sp.x() - a[0], sp.y() - a[1]], ab) / max(ab @ ab, 1e-9), 0, 1)
            d = np.hypot(*(a + t * ab - [sp.x(), sp.y()]))
            if d < best:
                best, at = d, i + 1
        cur['pts'].insert(at, self.N(sp))
        self.redraw()
        self.changed.emit()

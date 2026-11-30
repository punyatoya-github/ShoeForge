"""3D viewport (pyvista + Qt): last, upper, stitches and sole actors, ground grid, camera views, export."""
import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor

DIRS = {'iso': (.8, 1.1), 'side': (0, np.pi / 2), 'top': (0, .02), 'front': (np.pi / 2, np.pi / 2), 'bottom': (0, np.pi - .02)}
FINISH = {'leather': (.3, 20), 'suede': (0, 1), 'patent': (1, 90), 'mesh': (.1, 5)}


def _corners(lo, hi):
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])


class Viewer(QtInteractor):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.set_background('#e9e6df', top='#c9c4ba')
        self.enable_trackball_style()
        self.matrix = np.eye(4)
        self.last_mesh = self.sole_mesh = None
        self.parts = {}
        self.wire = self.hide_last = False
        self.gy = 0.0
        plane = pv.Plane(direction=(0, 1, 0), i_size=600, j_size=600, i_resolution=30, j_resolution=30)
        self.grid = self.add_mesh(plane, style='wireframe', color='#888888', opacity=.35, pickable=False, reset_camera=False)
        self.view('iso', fit=False)

    # --- actors -------------------------------------------------------
    def _remove(self, name):
        if name in self.parts:
            self.remove_actor(name, render=False)
            del self.parts[name]

    def _put(self, name, pd, phong=True, **kw):
        self._remove(name)
        a = self.add_mesh(pd, name=name, reset_camera=False, smooth_shading=False, **kw)
        if phong:
            a.prop.interpolation = 'Phong'
        self.parts[name] = a
        a.user_matrix = self.matrix
        return a

    def _apply(self):
        for a in self.parts.values():
            a.user_matrix = self.matrix
        self._ground()

    def set_last(self, mesh):
        self.last_mesh = mesh
        a = self._put('last', mesh.to_pv(), color='#caa47c', specular=.3, specular_power=20)
        a.prop.style = 'wireframe' if self.wire else 'surface'
        a.SetVisibility(not self.hide_last)
        self.render()

    def set_upper(self, shell, colors, finish, visible=True, hide_last=False):
        self._remove('upper')
        self.hide_last = bool(hide_last and shell is not None and visible)
        if shell is not None and visible:
            spec, power = FINISH[finish]
            self._put('upper', shell.to_pv(colors), scalars='rgb', rgb=True, specular=spec, specular_power=power)
        if 'last' in self.parts:
            self.parts['last'].SetVisibility(not self.hide_last)
        self.render()

    def set_stitches(self, lines):
        """lines: list of (k,3) polylines drawn as thin tubes on the surface."""
        self._remove('stitch')
        lines = [l for l in lines if len(l) >= 2]
        if lines:
            pts, cells, off = np.vstack(lines), [], 0
            for l in lines:
                cells += [len(l), *range(off, off + len(l))]
                off += len(l)
            self._put('stitch', pv.PolyData(pts, lines=np.array(cells)).tube(radius=.45, n_sides=6), phong=False, color='#1c1c1c')
        self.render()

    def set_sole(self, mesh, colors=None):
        self._remove('sole')
        self.sole_mesh = mesh
        if mesh is not None:
            self._put('sole', mesh.to_pv(colors, split=True), scalars='rgb', rgb=True, specular=.15, specular_power=10)
        self._ground()
        self.render()

    def set_wireframe(self, on):
        self.wire = on
        if 'last' in self.parts:
            self.parts['last'].prop.style = 'wireframe' if on else 'surface'
        self.render()

    def set_grid(self, on):
        self.grid.SetVisibility(on)
        self.render()

    def set_matrix(self, m):
        self.matrix = m
        self._apply()
        self.render()

    def set_ground(self, y):
        self.gy = float(y)
        self._ground()

    def _ground(self):
        y = self.gy
        if self.sole_mesh is not None:  # keep the sole on the grid
            y = min(y, (_corners(*self.sole_mesh.bbox) @ self.matrix[:3, :3].T)[:, 1].min())
        self.grid.position = (0, y, 0)

    # --- camera -------------------------------------------------------
    def world_bounds(self):
        c = _corners(*self.last_mesh.bbox) @ self.matrix[:3, :3].T
        return c.min(0), c.max(0)

    def view(self, name, fit=True):
        th, ph = DIRS[name]
        self._look(np.array([np.sin(ph) * np.sin(th), np.cos(ph), np.sin(ph) * np.cos(th)]), fit)

    def fit(self):
        pos, foc, _ = self.camera_position
        d = np.array(pos) - np.array(foc)
        self._look(d / np.linalg.norm(d) if np.linalg.norm(d) else np.array([.5, .5, .7]), True)

    def _look(self, d, fit):
        if self.last_mesh is None or not fit:
            c, r = np.zeros(3), 600.0
        else:
            lo, hi = self.world_bounds()
            c, r = (lo + hi) / 2, float((hi - lo).max()) * 2.2
        self.camera_position = [tuple(c + d * r), tuple(c), (0, 1, 0)]
        self.reset_camera_clipping_range()
        self.render()

    def export(self, path, which='last'):
        a = self.parts.get(which)
        if a is None:
            raise ValueError(f'No {which} to export')
        poly = a.mapper.dataset.copy()
        poly.transform(self.matrix, inplace=True)
        try:
            surf = poly.extract_surface(algorithm='dataset_surface')
        except TypeError:  # older pyvista
            surf = poly.extract_surface()
        surf.save(path)

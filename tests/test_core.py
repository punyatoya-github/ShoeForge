import numpy as np
import pytest

from lastlab.core.bus import Bus
from lastlab.core.store import Store, default_upper
from lastlab.features import generator as G
from lastlab.features.importer import parse_obj, parse_stl, process
from lastlab.features.transform import dimensions, matrix
from lastlab.core.store import default_transform


def test_generator_dimensions():
    s = G.PRESETS['sneaker']
    m = G.gen(s)
    lo, hi = m.bbox
    assert hi[0] - lo[0] == pytest.approx(s['L'], rel=1e-3)
    assert hi[2] - lo[2] == pytest.approx(s['W'], rel=.02)
    assert 200 < G.girth(s, s['ball']) < 400
    # outward orientation (positive volume)
    a, b, c = (m.v[m.f[:, i]] for i in range(3))
    assert np.einsum('ij,ij->i', a, np.cross(b, c)).sum() > 0


def test_stl_obj_import_roundtrip():
    stl = b"solid x\n" + b"".join(
        f"facet normal 0 0 0\nouter loop\nvertex {a}\nvertex {b}\nvertex {c}\nendloop\nendfacet\n".encode()
        for a, b, c in [("0 0 0", "1 0 0", "0 1 0"), ("0 0 0", "0 1 0", "0 0 1")]) + b"endsolid"
    v, f = parse_stl(stl)
    assert v.shape == (6, 3) and f.shape == (2, 3)
    v, f = parse_obj("v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf 1 2 3 4\n")
    assert f.shape == (2, 3)
    m = process(v, f)
    assert len(m.f) == 2


def test_transform_dims():
    m = G.gen(G.PRESETS['sneaker'])
    t = default_transform()
    t['sx'] = 110
    _, size = dimensions(m, t)
    assert size[0] == pytest.approx(m.bbox[1][0] * 2 * 1.1, rel=1e-6)
    assert np.allclose(matrix(default_transform()), np.eye(4))


def test_upper_build_panels_and_stitches():
    pytest.importorskip('pyvista')
    from lastlab.features.upper_design import STYLES, build
    from lastlab.core.store import default_shapes
    m = G.gen(G.PRESETS['sneaker'])
    u = {**default_upper(), **STYLES['derby'], 'shapes': default_shapes('derby')}
    shell, colors, stitches = build(m, u)
    assert shell is not None and len(colors) == len(shell.f) and stitches
    base_only, _, st0 = build(m, {**u, 'shapes': []})
    assert len(shell.f) > len(base_only.f) and not st0           # panels add layered faces
    u['margin'] = 0
    full, _, _ = build(m, u)
    assert len(full.f) > len(shell.f)                           # no feather -> more surface kept


def test_curves():
    from lastlab.core.curves import catmull_rom, offset_polygon, point_in_poly
    sq = [(0, 0), (1, 0), (1, 1), (0, 1)]
    c = catmull_rom(sq, True, 8)
    assert len(c) == 32
    assert point_in_poly(np.array([[.5, .5], [2, 2]]), c).tolist() == [True, False]
    big = offset_polygon(np.array(sq, float), .2)
    assert big[:, 0].min() < 0 and big[:, 0].max() > 1
    assert len(catmull_rom([(0, 0), (1, 1), (2, 0)], False, 8)) == 17


def test_outsole_patterns():
    from lastlab.features.outsole_patterns import PATTERNS, height
    X, Z = np.meshgrid(np.linspace(0, 60, 120), np.linspace(0, 30, 60), indexing='ij')
    for k in PATTERNS:
        h = height(k, X, Z, 8, .3)
        assert h.shape == X.shape and h.min() >= -1e-9 and h.max() <= 1 + 1e-9
        if k != 'none':
            assert h.min() < .1 and h.max() > .9               # has both land and grooves


def test_sole_build():
    pytest.importorskip('PySide6')
    from lastlab.core.store import default_sole
    from lastlab.features import sole
    m = G.gen(G.PRESETS['sneaker'])
    p = default_sole()
    mesh, col = sole.build(m, p)
    assert len(col) == len(mesh.f)
    a, b, c = (mesh.v[mesh.f[:, i]] for i in range(3))
    assert np.einsum('ij,ij->i', a, np.cross(b, c)).sum() > 0   # outward orientation
    assert mesh.bbox[0][1] < m.bbox[0][1]                       # sole sits below the last
    assert mesh.bbox[1][0] - mesh.bbox[0][0] > m.bbox[1][0] - m.bbox[0][0]   # overhang
    p['heel']['kind'] = p['fore']['kind'] = 'none'
    flat, _ = sole.build(m, p)
    assert len(flat.f) < len(mesh.f)                            # patterned sole uses a finer mesh


def test_store(tmp_path):
    bus, seen = Bus(), []
    bus.on('project:changed', seen.append)
    s = Store(bus, tmp_path / 'p.json')
    s.ensure()
    p = s.create('A')
    s.select(p['id'])
    s.remove(p['id'])
    assert seen and s.cur() is not None
    assert Store(bus, tmp_path / 'p.json').all()

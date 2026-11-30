# LastLab – Footwear CAD MVP (Python)

Desktop Python port of the LastLab web MVP, with the same module structure: projects, shoe last library/import, 3D view and manipulation, **last design** and **basic upper design**.

**Stack:** Python 3.10+, PySide6 (UI), pyvista + pyvistaqt (3D viewport), numpy (geometry).

## Run
```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
pytest                                               # unit tests (generator, importer, transform, upper, store)
```
Projects are saved to `~/.lastlab/projects.json` (override with the `LASTLAB_HOME` env var). Imported files are remembered by path, so they reload with the project.

## Features
| Module | What it does |
|---|---|
| Projects | Create / switch / delete projects |
| Library & import | 3 parametric lasts; import `.stl` / `.obj` (button, File menu or drag-and-drop). Imports are welded, centred, oriented length-along-X and scaled to mm |
| Viewer | Orbit / pan / zoom, Iso / Side / Top / Front / Fit, wireframe, ground grid |
| Transform | Scale L/W/H, rotate XYZ, mirror, Z-up fix, live dimensions in mm |
| Last design | Length, ball width, heel width, instep/back height, heel height, toe spring, ball position, toe shape, section shape; live ball and waist girth |
| Upper design | Real mesh shell offset from the last: style presets, material finish, thickness, sole margin (feather), collar height, throat length, base colour |
| **Panels & curves** | Pattern editor (bottom dock): draw closed spline **panels** (toe cap, quarter, overlays…) and open **style curves** (seams, eyestay lines) on the 2D side view of the last. Drag points, double-click to add, right-click to delete. Each panel has colour, layer lift and stitch outline; stitches and curves are projected onto both sides of the 3D upper |
| **Sole & outsole** | Sole generated from the last footprint (follows the underside, overhang, heel/forefoot thickness profile, rounded ends). **Tread patterns** per zone (heel / forefoot): waffle, stripes, herringbone, dots, staggered dots, with depth, pitch, groove width, flat rim, colours. Use the *Bottom* view to inspect |
| Export | File menu: export last, upper or sole as STL (with transform applied) |

## Structure (mirrors the JS version)
```
main.py                     bootstrap + main window (was index.html + js/main.js)
resources/style.qss         styles (was css/style.css)
lastlab/
  core/
    bus.py                  event bus
    ui.py                   slider / select / checkbox / colour / collapsible-section helpers
    store.py                project state + persistence
    curves.py               Catmull-Rom, point-in-polygon, polygon offset
    mesh.py                 numpy mesh helper (weld, orient, normals, pyvista conversion)
    model.py                builds last geometry for the current project
    viewer.py               3D viewport, camera views, export
  features/
    projects.py  library.py  importer.py  generator.py
    transform.py  last_design.py
    upper_design.py         base shell + panel layers + stitch projection
    panels.py               shape list / properties (PANELS & CURVES)
    curve_editor.py         2D spline editor widget
    sole_design.py          sole panel
    sole.py                 sole mesh generator (footprint, thickness, tread relief)
    outsole_patterns.py     procedural tread height fields
tests/test_core.py
```
Modules communicate through `Bus` events: `project:changed`, `geometry:changed`, `transform:changed`, `import:loaded`, `shapes:changed`, `shapes:reset`, `status`. Each feature is a class taking a shared `ctx` (bus, store, viewer, model, …) and exposing a `panel` widget.
To add a feature: create `lastlab/features/<name>.py`, instantiate it in `main.py`, and place its `panel` in the window.

## Differences from the JS version
- The upper is real geometry (subdivided, offset along normals, faces removed by the cut rules) instead of a shader, so it can be exported.
- Imports are welded on load, which removes the seams the web version could show, and are persisted by file path.
- Mouse: left-drag orbit, Shift+left or middle-drag pan, right-drag/wheel zoom (VTK trackball style).

## How panels work
Shapes are stored per project in normalised side-view coordinates (x: heel→toe, y: sole→top of the last's bounding box) and applied symmetrically to both sides. A panel selects the surface faces inside its spline and re-emits them as a layer offset by `thickness + lift`. Choosing a *Style preset* replaces the shapes with that preset's starting panels.

## Known limits
- Panels are side-view projections applied to both sides (no separate medial/lateral shapes, no panels wrapping under the foot); curves are projected stitch lines, not flattened patterns.
- The sole is a height-field slab: no separate midsole/cupsole wall shaping, heel breast or lug side walls yet.
- Upper zones assume x runs heel→toe; use "Flip heel/toe" for imports oriented the other way.
- No pattern flattening or DXF export yet; roadmap: pattern flattening + DXF, separate medial/lateral panels, midsole/heel modelling, custom tread shapes drawn with curves, undo/redo, project files with embedded meshes.

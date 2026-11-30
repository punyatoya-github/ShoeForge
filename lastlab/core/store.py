"""Project state + JSON persistence (~/.lastlab/projects.json, override with LASTLAB_HOME)."""
import json
import os
import random
import string
import time
from pathlib import Path


def rid():
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))


def default_transform():
    return dict(sx=100, sy=100, sz=100, rx=0, ry=0, rz=0, mir=False)


def shape(name, pts, color, kind='panel', lift=.6, stitch=True):
    """A pattern shape in normalised side-view coordinates (x: heel->toe, y: sole->top).
    kind 'panel' = closed spline region (layered over the base upper); 'curve' = open style line on the surface."""
    return dict(id=rid(), name=name, kind=kind, pts=[list(p) for p in pts], color=color, lift=lift, stitch=stitch, visible=True)


TOE_X = dict(sneaker=.8, derby=.84, boot=.8, pump=.9)
HEEL_X = dict(sneaker=.22, derby=.2, boot=.25, pump=.12)


def default_shapes(style='sneaker'):
    t, h = TOE_X[style], HEEL_X[style]
    out = [shape('Toe cap', [(1.1, -.1), (t, -.1), (t - .02, .3), (t + .03, .6), (t + .06, 1.1), (1.1, 1.1)], '#2b2b2b'),
           shape('Heel counter', [(-.1, -.1), (h, -.1), (h + .02, .3), (h - .02, .6), (h, 1.1), (-.1, 1.1)], '#b4531f')]
    if style == 'sneaker':
        out.append(shape('Side overlay', [(.3, .12), (.5, .2), (.62, .45), (.5, .7), (.32, .62), (.22, .35)], '#c9bfae'))
    if style in ('derby', 'boot'):
        out.append(shape('Seam line', [(.3, .92), (.5, .78), (.68, .6)], '#222222', kind='curve'))
    return out


def default_upper():
    return dict(on=True, style='sneaker', mat='leather', thick=2.5, margin=.7, collar=.72, throat=.3,
                flip=False, hideLast=False, c1='#e8e4dc', shapes=default_shapes('sneaker'))


def default_sole():
    return dict(on=True, thickHeel=26, thickFore=14, margin=2.5, border=5, split=.45, body='#f2efe8', tread='#2f2f2f',
                heel=dict(kind='waffle', depth=2.5, pitch=9, groove=.3),
                fore=dict(kind='herringbone', depth=2.5, pitch=8, groove=.3))


class Store:
    def __init__(self, bus, path=None):
        self.bus = bus
        home = Path(os.environ.get('LASTLAB_HOME', Path.home() / '.lastlab'))
        self.path = Path(path) if path else home / 'projects.json'
        self.data = self._load()

    def _load(self):
        try:
            return json.loads(self.path.read_text())
        except Exception:
            return {'projects': [], 'cur': None}

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, indent=1))
        except OSError:
            pass

    def all(self):
        return self.data['projects']

    def cur(self):
        return next((p for p in self.all() if p['id'] == self.data['cur']), None)

    def create(self, name=''):
        p = dict(id=rid() + hex(int(time.time()))[2:], name=name or f'Project {len(self.all()) + 1}', lastId='sneaker',
                 spec={}, t=default_transform(), upper=default_upper(), sole=default_sole(), **{'import': None})
        self.all().append(p)
        self.data['cur'] = p['id']
        self.save()
        return p

    def select(self, pid):
        self.data['cur'] = pid
        self.save()
        self.bus.emit('project:changed')

    def remove(self, pid):
        self.data['projects'] = [p for p in self.all() if p['id'] != pid]
        if not self.all():
            self.create('Untitled')
        if not self.cur():
            self.data['cur'] = self.all()[0]['id']
        self.save()

    def ensure(self):
        if not self.all():
            self.create('My first shoe')
        if not self.cur():
            self.data['cur'] = self.all()[0]['id']
        for p in self.all():
            p.setdefault('spec', {})
            p.setdefault('import', None)
            p['t'] = {**default_transform(), **p.get('t', {})}
            p['upper'] = {**default_upper(), **p.get('upper', {})}
            d = default_sole()
            s = {**d, **p.get('sole', {})}
            for z in ('heel', 'fore'):
                s[z] = {**d[z], **s.get(z, {})}
            p['sole'] = s

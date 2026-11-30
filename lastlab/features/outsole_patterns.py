"""Procedural outsole tread patterns. Each returns a height field in [0, 1] (1 = tread land, 0 = groove)
for plan-view coordinates X, Z (mm). `pitch` is the repeat length (mm), `g` the groove fraction (0.1 - 0.6)."""
import numpy as np

from lastlab.core.curves import smoothstep


def land(c, g, soft=.12):
    d = np.abs(2 * np.mod(c, 1.0) - 1)
    return 1 - smoothstep(1 - g - soft, 1 - g, d)


def waffle(X, Z, p, g):
    return land(X / p, g) * land(Z / p, g)


def stripes(X, Z, p, g):
    return land(X / p, g)


def herringbone(X, Z, p, g):
    zig = np.abs(np.mod(X / (2 * p), 1.0) * 2 - 1)
    return land(Z / p + zig * .9, g)


def dots(X, Z, p, g):
    r = np.hypot(np.mod(X / p + .5, 1) - .5, np.mod(Z / p + .5, 1) - .5)
    R = .5 * (1 - g) + .05
    return 1 - smoothstep(R - .1, R, r)


def staggered(X, Z, p, g):
    rows = .866 * p
    off = .5 * (np.floor(Z / rows) % 2)
    r = np.hypot(np.mod(X / p + off + .5, 1) - .5, (np.mod(Z / rows + .5, 1) - .5) * .866)
    R = .5 * (1 - g) + .05
    return 1 - smoothstep(R - .1, R, r)


PATTERNS = {'none': None, 'waffle': waffle, 'stripes': stripes, 'herringbone': herringbone,
            'dots': dots, 'staggered': staggered}


def height(kind, X, Z, pitch, groove):
    fn = PATTERNS.get(kind)
    return np.ones_like(X) if fn is None else fn(X, Z, max(pitch, 2.0), groove)

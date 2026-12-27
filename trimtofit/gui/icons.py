"""Small matching line icons, drawn at runtime so they look the same on every PC."""
import math

import customtkinter as ctk
from PIL import Image, ImageDraw

SCALE = 4          # draw large, then shrink for smooth edges
BASE = 20          # icon size in the UI


def _canvas():
    size = BASE * SCALE
    return Image.new('RGBA', (size, size), (0, 0, 0, 0)), size


def _w():
    return int(1.7 * SCALE)


def _scissors(d, s, c):
    w = _w()
    r = s * .16
    for cy in (s * .28, s * .72):
        d.ellipse([s * .1, cy - r, s * .1 + 2 * r, cy + r], outline=c, width=w)
    d.line([s * .38, s * .36, s * .9, s * .76], fill=c, width=w)
    d.line([s * .38, s * .64, s * .9, s * .24], fill=c, width=w)


def _speed(d, s, c):
    w = _w()
    box = [s * .1, s * .14, s * .9, s * .94]
    d.arc(box, 150, 390, fill=c, width=w)
    cx, cy = s * .5, s * .54
    angle = math.radians(-40)
    d.line([cx, cy, cx + math.cos(angle) * s * .3, cy + math.sin(angle) * s * .3], fill=c, width=w)
    d.ellipse([cx - w, cy - w, cx + w, cy + w], fill=c)


def _convert(d, s, c):
    w = _w()
    d.line([s * .12, s * .34, s * .82, s * .34], fill=c, width=w)
    d.line([s * .64, s * .16, s * .84, s * .34, s * .64, s * .52], fill=c, width=w, joint='curve')
    d.line([s * .88, s * .66, s * .18, s * .66], fill=c, width=w)
    d.line([s * .36, s * .48, s * .16, s * .66, s * .36, s * .84], fill=c, width=w, joint='curve')


def _merge(d, s, c):
    w = _w()
    d.line([s * .1, s * .2, s * .32, s * .2, s * .54, s * .5], fill=c, width=w, joint='curve')
    d.line([s * .1, s * .8, s * .32, s * .8, s * .54, s * .5], fill=c, width=w, joint='curve')
    d.line([s * .54, s * .5, s * .9, s * .5], fill=c, width=w)
    d.line([s * .72, s * .32, s * .9, s * .5, s * .72, s * .68], fill=c, width=w, joint='curve')


def _download(d, s, c):
    w = _w()
    d.line([s * .5, s * .1, s * .5, s * .64], fill=c, width=w)
    d.line([s * .28, s * .42, s * .5, s * .64, s * .72, s * .42], fill=c, width=w, joint='curve')
    d.line([s * .14, s * .66, s * .14, s * .88, s * .86, s * .88, s * .86, s * .66], fill=c,
           width=w, joint='curve')


def _play(d, s, c):
    d.polygon([s * .26, s * .16, s * .26, s * .84, s * .84, s * .5], fill=c)


def _pause(d, s, c):
    d.rectangle([s * .24, s * .16, s * .42, s * .84], fill=c)
    d.rectangle([s * .58, s * .16, s * .76, s * .84], fill=c)


def _stop(d, s, c):
    d.rectangle([s * .22, s * .22, s * .78, s * .78], fill=c)


def _to_playhead(d, s, c):
    w = _w()
    d.line([s * .78, s * .12, s * .78, s * .88], fill=c, width=w)
    d.line([s * .14, s * .5, s * .66, s * .5], fill=c, width=w)
    d.line([s * .32, s * .32, s * .14, s * .5, s * .32, s * .68], fill=c, width=w, joint='curve')


def _close(d, s, c):
    w = _w()
    d.line([s * .24, s * .24, s * .76, s * .76], fill=c, width=w)
    d.line([s * .76, s * .24, s * .24, s * .76], fill=c, width=w)


def _plus(d, s, c):
    w = _w()
    d.line([s * .5, s * .18, s * .5, s * .82], fill=c, width=w)
    d.line([s * .18, s * .5, s * .82, s * .5], fill=c, width=w)


def _minus(d, s, c):
    d.line([s * .18, s * .5, s * .82, s * .5], fill=c, width=_w())


def _fit(d, s, c):
    w = _w()
    d.line([s * .1, s * .5, s * .9, s * .5], fill=c, width=w)
    d.line([s * .28, s * .32, s * .1, s * .5, s * .28, s * .68], fill=c, width=w, joint='curve')
    d.line([s * .72, s * .32, s * .9, s * .5, s * .72, s * .68], fill=c, width=w, joint='curve')
    d.line([s * .04, s * .2, s * .04, s * .8], fill=c, width=w)
    d.line([s * .96, s * .2, s * .96, s * .8], fill=c, width=w)


def _up(d, s, c):
    w = _w()
    d.line([s * .5, s * .84, s * .5, s * .2], fill=c, width=w)
    d.line([s * .24, s * .44, s * .5, s * .18, s * .76, s * .44], fill=c, width=w, joint='curve')


def _down(d, s, c):
    w = _w()
    d.line([s * .5, s * .16, s * .5, s * .8], fill=c, width=w)
    d.line([s * .24, s * .56, s * .5, s * .82, s * .76, s * .56], fill=c, width=w, joint='curve')


def _batch(d, s, c):
    w = _w()
    for i, y in enumerate((.18, .38, .58)):
        x = .12 + i * .1
        d.rounded_rectangle([s * x, s * y, s * (x + .58), s * (y + .26)], radius=s * .05,
                            outline=c, width=w)


def _tags(d, s, c):
    w = _w()
    d.line([s * .12, s * .14, s * .5, s * .14, s * .88, s * .52, s * .52, s * .88, s * .12, s * .5,
            s * .12, s * .14], fill=c, width=w, joint='curve')
    r = s * .07
    d.ellipse([s * .3 - r, s * .32 - r, s * .3 + r, s * .32 + r], outline=c, width=w)


def _record(d, s, c):
    w = _w()
    d.rounded_rectangle([s * .36, s * .08, s * .64, s * .6], radius=s * .14, outline=c, width=w)
    d.arc([s * .2, s * .3, s * .8, s * .76], 0, 180, fill=c, width=w)
    d.line([s * .5, s * .76, s * .5, s * .92], fill=c, width=w)
    d.line([s * .34, s * .92, s * .66, s * .92], fill=c, width=w)


def _dot(d, s, c):
    d.ellipse([s * .2, s * .2, s * .8, s * .8], fill=c)


def _info(d, s, c):
    w = _w()
    d.ellipse([s * .1, s * .1, s * .9, s * .9], outline=c, width=w)
    d.line([s * .5, s * .44, s * .5, s * .72], fill=c, width=w)
    r = s * .055
    d.ellipse([s * .5 - r, s * .28 - r, s * .5 + r, s * .28 + r], fill=c)


def _help(d, s, c):
    w = _w()
    d.ellipse([s * .1, s * .1, s * .9, s * .9], outline=c, width=w)
    d.arc([s * .34, s * .24, s * .66, s * .54], 180, 400, fill=c, width=w)
    d.line([s * .5, s * .54, s * .5, s * .62], fill=c, width=w)
    r = s * .05
    d.ellipse([s * .5 - r, s * .74 - r, s * .5 + r, s * .74 + r], fill=c)


DRAW = {'info': _info, 'help': _help, 'up': _up, 'down': _down, 'batch': _batch, 'tags': _tags, 'record': _record, 'dot': _dot,
'play': _play, 'pause': _pause, 'stop': _stop, 'to_playhead': _to_playhead,
        'close': _close, 'plus': _plus, 'minus': _minus, 'fit': _fit,
        'trim': _scissors, 'speed': _speed, 'convert': _convert, 'merge': _merge,
        'youtube': _download}


def _render(name, color):
    img, size = _canvas()
    DRAW[name](ImageDraw.Draw(img), size, color)
    return img.resize((BASE * 2, BASE * 2), Image.LANCZOS)


_cache = {}


def icon(name, light='#2b2b2b', dark='#dcdcdc', size=BASE):
    """A CTkImage for the named icon, with colours for light and dark mode."""
    key = (name, light, dark, size)
    if key not in _cache:
        _cache[key] = ctk.CTkImage(light_image=_render(name, light),
                                   dark_image=_render(name, dark), size=(size, size))
    return _cache[key]

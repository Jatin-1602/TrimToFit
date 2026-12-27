"""Parse and format times like 10.5, 1:02.250 or 1:02:03.25 (milliseconds precision)."""
import re

_PATTERN = re.compile(r'(?:\d+:){0,2}\d+(?:\.\d{1,3})?')


def parse_time(value: str) -> int:
    """Return milliseconds for seconds, m:ss(.mmm) or h:mm:ss(.mmm). Raise ValueError if invalid."""
    value = value.strip()
    if not _PATTERN.fullmatch(value):
        raise ValueError('Use seconds or h:mm:ss.sss, for example 1:15.250.')
    parts = value.split(':')
    if any(float(n) >= 60 for n in parts[1:]):
        raise ValueError('Minutes and seconds after a colon must be below 60.')
    total = 0.
    for n in parts:
        total = 60 * total + float(n)
    return round(total * 1000)


def format_time(ms: int, hours: bool = False) -> str:
    """Format milliseconds as m:ss.mmm, or h:mm:ss.mmm when needed or requested."""
    ms = max(0, int(round(ms)))
    h, rest = divmod(ms, 3600000)
    m, rest = divmod(rest, 60000)
    s, milli = divmod(rest, 1000)
    if h or hours:
        return f'{h}:{m:02d}:{s:02d}.{milli:03d}'
    return f'{m}:{s:02d}.{milli:03d}'


def format_length(ms: int) -> str:
    """Short human length, e.g. 7.5 s, 2:03.0 or 1:02:03."""
    seconds = max(0, ms) / 1000
    if seconds < 60:
        return f'{seconds:.1f} s'
    m, s = divmod(seconds, 60)
    if m < 60:
        return f'{int(m)}:{s:04.1f}'
    h, m = divmod(int(m), 60)
    return f'{h}:{m:02d}:{int(s):02d}'

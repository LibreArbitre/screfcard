"""Card backgrounds without "Elite: Dangerous" in their title.

Most of EDRefCard's template images carry their title in the image itself:
"Elite: Dangerous VKB Gladiator Bindings". For Star Citizen the first words
are taken out and the rest of the title is moved up against the left margin:
"VKB Gladiator Bindings", like the titles of the photo cards. Only the letters
move: the leader lines that run under some titles stay where they are.

PREFIXES lists the templates whose title starts with Elite's name, with a
hash of each image as it was checked. A template that EDRefCard changes no longer matches its hash: it is
left as it is until the table is checked again (tests/sc/test_titles.py fails
meanwhile). The result is kept in the configs volume.
"""
import hashlib
import os
import tempfile
from collections import deque
from pathlib import Path

from PIL import Image

RES = Path(__file__).resolve().parents[1] / 'res'
TOP_BAND = 0.14       # the title sits in this top share of the image
INK = 128             # darker than this is ink
FRINGE = 245          # the smoothed edge of a letter: lighter, but part of it

# template name: sha1 of the image as checked (first 12 characters). Two words
# go ("Elite:" and "Dangerous"), and the dash that may follow them.
PREFIXES = {
    'chcombat': '6e742e0b8fe9',
    'chfighter': 'f587d3d2ba62',
    'chproflightquadrant': 'fcd19b129823',
    'chpropedals': 'd0ddce37fcc9',
    'chquadrant': 'b8f3d9eb8d18',
    'cobram5': 'dccdd65dfc92',
    'cougar': '0c81a3a5827a',
    'crosswind': '143235fa031b',
    'ds4': '668916281934',
    'extreme3dpro': '633a63fccd1e',
    'f710': '4b250439a514',
    'fly5': '66e0825b493d',
    'g940': 'bd680555f7a8',
    'g940pedals': '5114cc0e25d3',
    'gladiator': '3b665757cb07',
    'gtwheel': 'dc97a0f5caa9',
    'hotas4': 'e896af55024b',
    'hotascougar': '60942bcb54e3',
    'hotasx': '616d2dc3a462',
    'keyboard': 'bc379f3d4562',
    'keyboard-layout': 'bc379f3d4562',
    'proflightcombatpedals': '3f00f98c3ede',
    'proflightpedals': 'ee9d664a36ee',
    'sabretooth': 'ae4a220a38f9',
    'sidepanelcontroldeck': '9fb2a92b2775',
    'slawbf109pedals': 'a99e053c09a1',
    'stickx': '149ee6939885',
    't16000m': 'b88f7742498f',
    't16000mfcs': '933cd7ef804f',
    'tca-left': '92787c4f4a97',
    'tca-right': '3830dcd36af2',
    'tfrp': '02243a855ad7',
    'tpr-rudder': '496237fc9499',
    'vkb-gladiator-nxt-premium-left': '27bbe5d863fb',
    'vkb-gladiator-nxt-premium-left-ota': '93d1cf01616b',
    'vkb-gladiator-nxt-premium-right': '39d90b7e8cbc',
    'vkb-gladiator-nxt-premium-right-ota': 'a421bc455af8',
    'vkb-gnx-ww2-throttle': '7b317be594c0',
    'vkb-kosmosima-scg-left': '6963bbefc880',
    'vkb-kosmosima-scg-right': '9789fa0daff8',
    'vkb-stecs-1': '555e07ae54ba',
    'vkb-stecs-2': '4f3ad56977ca',
    'vpc-warbrd-delta-left': 'd055360b3e3d',
    'vpc-warbrd-delta-right': '87f7f73f324a',
    'warthog': '1e818baf7550',
    'x45': '5d4ae758f850',
    'x52': 'cb9cb7d89396',
    'x52pro': '9e8edc2b2037',
    'x55': '5fd2b04efd92',
    'x56': '819f60bd100e',
    'xbox': '3f99f8713c1b',
    'xboxelite': '506630a79881',
}

# Templates whose title does not name Elite (VIRPIL, Winwing): left as they are
NO_PREFIX = {'vpc-alpha-left', 'vpc-alpha-prime-left', 'vpc-alpha-prime-right', 'vpc-alpha-right', 'vpc-controlpanel2', 'vpc-flnkr-grip', 'vpc-mongoost-50cm2-throttle', 'vpc-mongoost-50cm3-throttle', 'vpc-mongoost-50cm3-throttle-32b', 'winwing-orion-throttle2-f18-handle', 'winwing-ursa-minor-fighter-left', 'winwing-ursa-minor-fighter-right'}

_cache = {}


def digest(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()[:12]


def _cap_rows(gray, band_height):
    """(top, base) of the first word: its rows from the first inked one down to the next blank one."""
    corner = gray.crop((0, 0, int(gray.width * 0.14), band_height))
    px = corner.load()
    inked = [any(px[x, y] < INK for x in range(corner.width)) for y in range(corner.height)]
    if True not in inked:
        return None
    top = inked.index(True)
    base = top
    while base < len(inked) and inked[base]:
        base += 1
    return top, base


def _word_starts(gray, top, base):
    """(start, end) of each word of the title.

    Two words are further apart than the letters of a word: the gap that
    separates words is set from this title's own letter spacing.
    """
    px = gray.load()
    columns = [any(px[x, y] < INK for y in range(top, base)) for x in range(gray.width)]
    runs, x = [], 0          # (start, end) of inked runs
    while x < len(columns):
        if columns[x]:
            start = x
            while x < len(columns) and columns[x]:
                x += 1
            runs.append((start, x))
        x += 1
    gaps = sorted(b[0] - a[1] for a, b in zip(runs, runs[1:]))
    if not gaps:
        return []
    letter_gap = gaps[len(gaps) // 2]       # most gaps are between letters
    word_gap = max(letter_gap * 1.6, 3)
    words = [list(runs[0])]
    for start, end in runs[1:]:
        if start - words[-1][1] > word_gap:
            words.append([start, end])
        else:
            words[-1][1] = end
    return [tuple(w) for w in words]


def _glyphs(gray, top, base, bottom):
    """Connected shapes of the title band that are letters (not leader lines)."""
    cap = base - top
    width, px = gray.width, gray.load()
    seen = set()
    shapes = []
    for y0 in range(top, base):
        for x0 in range(width):
            if (x0, y0) in seen or px[x0, y0] >= INK:
                continue
            pixels, queue = [], deque([(x0, y0)])
            seen.add((x0, y0))
            while queue:
                x, y = queue.popleft()
                pixels.append((x, y))
                for nx in (x - 1, x, x + 1):
                    for ny in (y - 1, y, y + 1):
                        if 0 <= nx < width and 0 <= ny < bottom and (nx, ny) not in seen \
                                and px[nx, ny] < FRINGE:
                            seen.add((nx, ny))
                            queue.append((nx, ny))
            xs = [p[0] for p in pixels]
            ys = [p[1] for p in pixels]
            w, h = max(xs) - min(xs), max(ys) - min(ys)
            # a letter is no wider than a few caps; a leader line is long and thin
            if w <= 3 * cap and h <= 1.7 * cap and not (h < 0.2 * cap and w > 0.8 * cap):
                shapes.append((min(xs), max(xs), min(ys), max(ys), pixels))
    # pieces of letters just under the baseline (the tail of a Q, a comma):
    # small, starting right under the base, below a letter
    for y0 in range(base, min(bottom, base + int(0.15 * cap) + 1)):
        for x0 in range(width):
            if (x0, y0) in seen or px[x0, y0] >= INK:
                continue
            pixels, queue = [], deque([(x0, y0)])
            seen.add((x0, y0))
            while queue:
                x, y = queue.popleft()
                pixels.append((x, y))
                for nx in (x - 1, x, x + 1):
                    for ny in (y - 1, y, y + 1):
                        if 0 <= nx < width and 0 <= ny < bottom and (nx, ny) not in seen \
                                and px[nx, ny] < FRINGE:
                            seen.add((nx, ny))
                            queue.append((nx, ny))
            xs = [p[0] for p in pixels]
            ys = [p[1] for p in pixels]
            left, right = min(xs), max(xs)
            if right - left <= cap and max(ys) - min(ys) <= 0.5 * cap \
                    and any(s[0] <= right and left <= s[1] for s in shapes):
                shapes.append((left, right, min(ys), max(ys), pixels))
    return shapes


def retitle(source, target, words=2):
    """Write source without the first words of its title; False when that fails."""
    image = Image.open(source).convert('RGB')
    gray = image.convert('L')
    band = int(gray.height * TOP_BAND)
    rows = _cap_rows(gray, band)
    if not rows:
        return False
    top, base = rows
    cap = base - top
    if cap < 10:
        return False
    found = _word_starts(gray.crop((0, 0, gray.width, band)), top, base)
    if len(found) <= words:
        return False
    bottom = min(band, base + int(cap * 0.45))
    shapes = _glyphs(gray, top, base, bottom)
    # a dash after "Dangerous" goes too: a word made only of short flat shapes
    index = words
    while index < len(found) - 1:
        start, end = found[index]
        inside = [s for s in shapes if start - 3 <= (s[0] + s[1]) / 2 <= end + 3]
        if inside and all(s[3] - s[2] < 0.35 * cap for s in inside):
            index += 1
        else:
            break
    x0, keep = found[0][0], found[index][0]
    src = image.copy().load()
    out = image.load()
    moved = []
    for left, right, _, _, pixels in shapes:
        for x, y in pixels:
            out[x, y] = (255, 255, 255)
        if (left + right) / 2 >= keep:    # by its middle: the smoothed edge reaches a little further
            moved.append(pixels)
    # the faint halo that JPEG leaves around a letter: light pixels next to an
    # erased one (the dark leader lines are not touched)
    erased = {p for _, _, _, _, pixels in shapes for p in pixels}
    gray_px = gray.load()
    for x, y in erased:
        for nx in range(x - 3, x + 4):
            for ny in range(y - 3, y + 4):
                if 0 <= nx < gray.width and 0 <= ny < bottom and (nx, ny) not in erased \
                        and gray_px[nx, ny] >= INK:
                    out[nx, ny] = (255, 255, 255)
    shift = keep - x0
    for pixels in moved:
        for x, y in pixels:
            out[x - shift, y] = src[x, y]
    image.save(target, quality=92)
    return True


def template_for(cache_dir):
    """The renderer's hook (scripts.renderer.TEMPLATE_OVERRIDES): name -> retitled path or None."""
    cache_dir = Path(cache_dir)

    def lookup(name):
        stem = Path(name).stem
        if stem not in PREFIXES:
            return None
        source = RES / name
        if not source.is_file():
            return None
        stat = source.stat()
        key = (name, stat.st_size, stat.st_mtime_ns)
        if key in _cache:
            return _cache[key]
        checked = PREFIXES[stem]
        current = digest(source)
        result = None
        if current == checked:
            target = cache_dir / f'{stem}.{current}.jpg'
            if not target.is_file():
                cache_dir.mkdir(parents=True, exist_ok=True)
                fd, temp = tempfile.mkstemp(dir=cache_dir, suffix='.jpg')
                os.close(fd)
                try:
                    if retitle(source, temp):
                        os.replace(temp, target)
                finally:
                    if os.path.exists(temp):
                        os.unlink(temp)
            if target.is_file():
                result = str(target)
        _cache[key] = result
        return result

    return lookup

"""The Star Citizen site around the shared pages.

Most pages are EDRefCard's own templates. Rather than copying them (every
copy is a merge conflict waiting to happen), the few Elite Dangerous words
they hold are rewritten in the HTML they produce. Each rewrite names the
shared template its text comes from: tests/sc/test_site.py checks the text is
still there, so a change in EDRefCard shows up as a failing test instead of
an Elite word on the Star Citizen site.

The home and base templates, which differ throughout, are copies in
sc/templates/ (docs/FORK.md).
"""
import datetime
import re
from pathlib import Path

from flask import abort, request, send_from_directory, url_for

STATIC = Path(__file__).resolve().parent / 'static'
# French and German pages in Star Citizen words, read over EDRefCard's catalogue
TRANSLATIONS = Path(__file__).parent / 'translations'
# Pages of EDRefCard's catalogue features, which Star Citizen does not have
# (game.SC.features): Elite's news, the controller change, the card search
ELITE_ONLY_PAGES = {'/changelog', '/transpose', '/search'}
# Retitled card backgrounds (sc/titles.py), kept in the configs volume
TITLES_CACHE = 'sc-cache/templates'

# Official images from the RSI Fankit (banner ships, Made by the Community
# logo) are not in the public repository: re-publishing them there would hand
# them out for download. They live in the site's data volume, in
# configs/sc-assets/ (hero/*.jpg, made-by-the-community.png), copied by hand.
ASSETS = 'sc-assets'
_ASSET_TYPES = {'.jpg', '.jpeg', '.png'}
HERO_ALT = 'Star Citizen ship, official artwork from the RSI Fankit'

# (shared template, text as it is in that template, regex on the rendered page, replacement)
REWRITES = [
    ('refcard.html', '<h1>EDRefCard</h1>', r'<h1>EDRefCard</h1>', '<h1>SCRefCard</h1>'),
    ('error.html', '<h1>EDRefCard</h1>', r'<h1>EDRefCard</h1>', '<h1>SCRefCard</h1>'),
    ('card_pending.html', '<h1>EDRefCard</h1>', r'<h1>EDRefCard</h1>', '<h1>SCRefCard</h1>'),
    ('refcard.html', "Download .binds", r'Download \.binds', 'Download layout file'),
    ('refcard.html', 'My Elite Dangerous Bindings (EDRefCard)',
     r'My Elite Dangerous Bindings \(EDRefCard\)', 'My Star Citizen bindings (SCRefCard)'),
    ('refcard.html', 'Check out my Elite Dangerous bindings!',
     r'Check out my Elite Dangerous bindings!', 'Check out my Star Citizen bindings!'),
    ('refcard.html', 'You can replace your existing custom binds file with the downloaded .binds file',
     r'You can replace your existing custom binds file with the downloaded \.binds file to use these\s+controls\.',
     'Put the downloaded file in your StarCitizen\\LIVE\\user\\client\\0\\controls\\mappings '
     'folder and load it from Control Profiles to use these controls.'),
    ('contact.html', 'the thread on the official Elite: Dangerous forums',
     r'the thread on the official Elite: Dangerous forums', 'the SCRefCard issue tracker on GitHub'),
    ('devices.html', 'https://forums.frontier.co.uk/threads/627609/',
     r'https://forums\.frontier\.co\.uk/threads/627609/', 'https://github.com/LibreArbitre/screfcard/issues'),
    ('devices.html', 'Request support on the forums', r'Request support on the forums', 'Request it on GitHub'),
    ('devices.html', 'EDRefCard supports the following controllers',
     r'EDRefCard supports the following controllers', 'SCRefCard supports the following controllers'),
    ('contact.html', 'edrefcard.info/binds/', r'(?<![\w.])edrefcard\.info/binds/', 'sc.edrefcard.info/binds/'),
    ('contact.html', 'cmdr@example.com', r'cmdr@example\.com', 'citizen@example.com'),
    ('privacy.html', 'The <code>.binds</code> files you upload',
     r'The <code>\.binds</code> files you upload', 'The layout files you upload'),
]

# End of the notice about inputs a controller does not have (notices._COVERAGE_EXTRA).
# Elite Dangerous writes default bindings for every controller; a layout only holds
# what the player set, so such a binding was most likely made for another stick.
# French and German: sc/translations.
EXTRA_INPUTS = ('They usually come from a preset loaded in the game: there is nothing to report.',
                'Star Citizen numbers the controllers (js1, js2...) and this order can change: these '
                'bindings may have been made for another controller. Check the order in the game.')

_COMPILED = [(re.compile(pattern), replacement) for _, _, pattern, replacement in REWRITES]
_COMPILED.append((re.compile(re.escape(EXTRA_INPUTS[0])), EXTRA_INPUTS[1]))
_TITLE = re.compile(r'<title>(.*?)</title>', re.S)


def _title(match):
    text = match.group(1).replace('EDRefCard', 'SCRefCard')
    text = text.replace('Elite: Dangerous', 'Star Citizen').replace('Elite Dangerous', 'Star Citizen')
    return f'<title>{text}</title>'


# The stored layout keeps the internal name <id>.binds; the browser saves it
# under the name the game gives exported layouts.
DOWNLOAD = ('refcard.html', 'href="{{ binds_url }}" class="btn-secondary" download')
_DOWNLOAD = re.compile(r'href="([^"]*/([^"/]+)\.binds)" class="btn-secondary" download(?=[\s>])')


def rewrite(html):
    """The page with its Elite Dangerous words written for Star Citizen."""
    html = _TITLE.sub(_title, html, count=1)
    html = _DOWNLOAD.sub(lambda m: f'href="{m.group(1)}" class="btn-secondary" '
                                   f'download="layout_{m.group(2)}_exported.xml"', html)
    for pattern, replacement in _COMPILED:
        html = pattern.sub(replacement.replace('\\', '\\\\'), html)
    return html


def _assets_dir():
    from scripts.models import Config
    return Config.configsPath() / ASSETS


def hero_images():
    """Banner images present in the data volume, in name order."""
    folder = _assets_dir() / 'hero'
    return sorted(p.name for p in folder.glob('*.jpg')) if folder.is_dir() else []


def hero_of(day, names):
    """The banner image of a day: the same for everyone all day, a new one each day."""
    return names[day.toordinal() % len(names)] if names else None


def hero():
    """{url, alt} of today's banner image, None when the volume holds none."""
    name = hero_of(datetime.date.today(), hero_images())
    if name is None:
        return None
    return {'url': url_for('sc_asset', name=f'hero/{name}'), 'alt': HERO_ALT}


def asset_url(name):
    """Address of a file of configs/sc-assets/, None when it is missing."""
    return url_for('sc_asset', name=name) if (_assets_dir() / name).is_file() else None


def setup(app):
    """Start-up work of the Star Citizen site (game.SC.setup)."""
    from .catalogue import register_styles
    register_styles()

    from scripts import renderer
    from scripts.models import Config
    from . import titles
    renderer.CARD_GAME_LABEL = 'Star Citizen'
    if not any(getattr(hook, 'sc_titles', False) for hook in renderer.TEMPLATE_OVERRIDES):
        hook = titles.template_for(Config.configsPath() / TITLES_CACHE)
        hook.sc_titles = True
        renderer.TEMPLATE_OVERRIDES.append(hook)

    import i18n
    if TRANSLATIONS not in i18n.OVERLAYS:
        i18n.OVERLAYS.append(TRANSLATIONS)
        i18n._catalog.cache_clear()

    def sc_asset(name):
        if Path(name).suffix.lower() not in _ASSET_TYPES:
            abort(404)
        return send_from_directory(_assets_dir(), name, max_age=86400)

    app.add_url_rule('/sc-assets/<path:name>', 'sc_asset', sc_asset)

    from . import convert_site
    convert_site.register(app)
    app.jinja_env.globals.update(sc_hero=hero, sc_asset=asset_url)

    @app.before_request
    def _sc_favicon():
        if request.path == '/favicon.ico':
            return send_from_directory(STATIC, 'favicon.ico', max_age=86400)
        if request.path == '/apple-touch-icon.png':
            return send_from_directory(STATIC, 'sc-mark-256.png', max_age=86400)
        if request.path.rstrip('/') in ELITE_ONLY_PAGES:
            abort(404)
        return None

    @app.after_request
    def _sc_words(response):
        if request.endpoint in convert_site.ENDPOINTS:
            return response   # these pages speak of Elite Dangerous on purpose
        if response.mimetype == 'text/html' and not response.direct_passthrough:
            response.set_data(rewrite(response.get_data(as_text=True)))
        return response

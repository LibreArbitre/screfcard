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
import re
from pathlib import Path

from flask import request, send_from_directory

STATIC = Path(__file__).resolve().parent / 'static'

# (shared template, text as it is in that template, regex on the rendered page, replacement)
REWRITES = [
    ('refcard.html', '<h1>EDRefCard</h1>', r'<h1>EDRefCard</h1>', '<h1>SCRefCard</h1>'),
    ('error.html', '<h1>EDRefCard</h1>', r'<h1>EDRefCard</h1>', '<h1>SCRefCard</h1>'),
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

_COMPILED = [(re.compile(pattern), replacement) for _, _, pattern, replacement in REWRITES]
_TITLE = re.compile(r'<title>(.*?)</title>', re.S)


def _title(match):
    text = match.group(1).replace('EDRefCard', 'SCRefCard')
    text = text.replace('Elite: Dangerous', 'Star Citizen').replace('Elite Dangerous', 'Star Citizen')
    return f'<title>{text}</title>'


# The stored layout keeps the internal name <id>.binds; the browser saves it
# under the name the game gives exported layouts.
DOWNLOAD = ('refcard.html', 'href="{{ binds_url }}" class="btn-secondary" download>')
_DOWNLOAD = re.compile(r'href="([^"]*/([^"/]+)\.binds)" class="btn-secondary" download>')


def rewrite(html):
    """The page with its Elite Dangerous words written for Star Citizen."""
    html = _TITLE.sub(_title, html, count=1)
    html = _DOWNLOAD.sub(lambda m: f'href="{m.group(1)}" class="btn-secondary" '
                                   f'download="layout_{m.group(2)}_exported.xml">', html)
    for pattern, replacement in _COMPILED:
        html = pattern.sub(replacement.replace('\\', '\\\\'), html)
    return html


def setup(app):
    """Start-up work of the Star Citizen site (game.SC.setup)."""
    from .catalogue import register_styles
    register_styles()

    @app.before_request
    def _sc_favicon():
        if request.path == '/favicon.ico':
            return send_from_directory(STATIC, 'favicon.ico', max_age=86400)
        return None

    @app.after_request
    def _sc_words(response):
        if response.mimetype == 'text/html' and not response.direct_passthrough:
            response.set_data(rewrite(response.get_data(as_text=True)))
        return response

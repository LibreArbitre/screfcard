"""French and German pages of the Star Citizen site (www/sc/translations)."""
import re
import unittest
from pathlib import Path

from babel.messages.extract import extract_from_dir
from babel.messages.pofile import read_po

import i18n
from sc import site
from sc.catalogue import GROUPS

WWW = Path(__file__).resolve().parents[2] / 'www'
LANGS = ('fr', 'de')
# RSI gives the exact words of these notices: they stay in English.
ENGLISH_ONLY = ('This is an unofficial Star Citizen fan site',)
ELITE = re.compile(r'Elite|EDRefCard|\.binds|CMDR|Frontier|Odyssey|Horizons')
# The footer credits EDRefCard on purpose.
CREDIT = 'open source, built on EDRefCard'
PLACEHOLDER = re.compile(r'%\(\w+\)s')


def _po(path):
    with open(path, 'rb') as fh:
        return read_po(fh)


def _overlay(lang):
    return _po(site.TRANSLATIONS / f'{lang}.po')


def _main(lang):
    return _po(WWW / 'translations' / lang / 'LC_MESSAGES' / 'messages.po')


def _sc_template_ids():
    found = extract_from_dir(str(WWW / 'sc' / 'templates'), method_map=[('*.html', 'jinja2')],
                             options_map={'*.html': {'extensions': 'jinja2.ext.i18n', 'trimmed': 'true'}})
    return {msg if isinstance(msg, str) else msg[0] for _, _, msg, _, _ in found}


def _converter_ids():
    """Texts of the converter from Elite Dangerous: its two pages, its link on
    the home page, its messages and the notes of its table. They name Elite
    Dangerous and its .binds files on purpose."""
    from babel.messages.extract import extract_from_file
    from sc import convert_site
    ids = set(convert_site.texts())
    found = extract_from_file('python', str(WWW / 'sc' / 'convert_site.py'), keywords={'_': None})
    ids |= {msg if isinstance(msg, str) else msg[0] for _, msg, _, _ in found}
    for name in ('convert.html', 'convert_result.html'):
        found = extract_from_file('jinja2', str(WWW / 'sc' / 'templates' / name),
                                  options={'extensions': 'jinja2.ext.i18n', 'trimmed': 'true'})
        ids |= {msg if isinstance(msg, str) else msg[0] for _, msg, _, _ in found}
    return ids | {text for text in _sc_template_ids() if 'Elite Dangerous' in text}


def _notice_ids():
    """Texts of the card page notices (www/notices.py), translated at display time."""
    from babel.messages.extract import extract_from_file
    found = extract_from_file('python', str(WWW / 'notices.py'), keywords={'gettext': None})
    return {msg if isinstance(msg, str) else msg[0] for _, msg, _, _ in found}


class OverlayTests(unittest.TestCase):
    def test_every_entry_still_matches_a_text_of_the_site(self):
        # Fails when EDRefCard rewords one of these texts: update the .po then.
        known = {m.id for m in _main('fr') if m.id} | _sc_template_ids() | set(GROUPS) | _notice_ids()
        known |= _converter_ids()
        for lang in LANGS + ('en',):
            for message in _overlay(lang):
                if message.id:
                    self.assertIn(message.id, known, f'{lang}: {message.id!r}')

    def test_no_elite_words_left(self):
        converter = _converter_ids()
        for lang in LANGS + ('en',):
            for message in _overlay(lang):
                if message.id and message.id != CREDIT and message.id not in converter:
                    self.assertIsNone(ELITE.search(message.string), f'{lang}: {message.string!r}')

    def test_placeholders_kept(self):
        for lang in LANGS:
            for message in _overlay(lang):
                if message.id:
                    self.assertEqual(sorted(PLACEHOLDER.findall(message.id)),
                                     sorted(PLACEHOLDER.findall(message.string)), message.id)

    def test_every_star_citizen_text_is_translated(self):
        for lang in LANGS:
            done = {m.id for m in _main(lang) if m.id and m.string}
            done |= {m.id for m in _overlay(lang) if m.id and m.string}
            for text in _sc_template_ids() | set(GROUPS) | _converter_ids():
                if not text.startswith(ENGLISH_ONLY):
                    self.assertIn(text, done, f'{lang}: {text!r}')

    def test_overlay_wins_over_edrefcard(self):
        saved = list(i18n.OVERLAYS)
        try:
            i18n.OVERLAYS[:] = [site.TRANSLATIONS]
            i18n._catalog.cache_clear()
            self.assertEqual(i18n._catalog('fr').gettext('Download .binds'), 'Télécharger le profil')
            self.assertEqual(i18n._catalog('de').gettext('Weapons'), 'Waffen')
            # EDRefCard's own translations are still there
            self.assertEqual(i18n._catalog('fr').gettext('Contact'), _main('fr').get('Contact').string)
            missing = 'The .binds file for this configuration is missing from the server. ' \
                      'Showing archived images if available.'
            self.assertIn('layout file', i18n._catalog('en').gettext(missing))
        finally:
            i18n.OVERLAYS[:] = saved
            i18n._catalog.cache_clear()


if __name__ == '__main__':
    unittest.main()

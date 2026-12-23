"""EDRefCard's drawing on request (December 2026), as the Star Citizen site needs it."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import game
import web
from sc import devices, parser

WWW = Path(__file__).resolve().parents[2] / 'www'
STICK = '<options type="joystick" instance="{0}" Product="{1}"/>'
BIND = '<action name="v_eject"><rebind input="js{0}_button1"/></action>'
EVO = ' VKBsim Gladiator EVO R {0200231D-0000-0000-0000-504944564944}'


def layout(products, binds=()):
    sticks = ''.join(STICK.format(i, p) for i, p in enumerate(products, 1))
    return (f'<ActionMaps profileName="t">{sticks}<actionmap name="m">'
            f'{"".join(BIND.format(i) for i in binds)}</actionmap></ActionMaps>')


class HardwareTests(unittest.TestCase):
    def test_a_layout_names_its_controllers_for_the_render_cache(self):
        xml = layout([EVO, 'T.16000M {B10A044F-0000-0000-0000-504944564944}', 'odd'])
        self.assertEqual(game.SC.hardware_ids(xml), {'231D0200', 'T16000M', '044FB10A', 'SCJoystick3'})
        self.assertEqual(game.SC.hardware_ids('not a layout'), set())
        self.assertEqual(game.ED.hardware_ids('<A><Primary Device="231D0200" Key="Joy_1"/></A>'), {'231D0200'})

    def test_a_published_photo_card_draws_the_cards_of_its_stick_again(self):
        with mock.patch.dict(os.environ, {'GAME': 'sc'}), \
             mock.patch.object(web.Config, 'webRoot', return_value='https://x/'), \
             mock.patch.object(web.database, 'get_render_dependencies', return_value=([], [])) as asked:
            web._render_signature(layout([EVO]), ['Flight'], 'None', 'text')
        self.assertIn('231D0200', asked.call_args.args[0])

    def test_the_star_citizen_code_and_words_count_as_drawing_code(self):
        matched = {p.name for pattern in game.SC.drawing for p in WWW.glob(pattern)}
        self.assertLessEqual({'game.py', 'catalogue.py', 'inputs.py', 'titles.py', 'actions.json',
                              'actions_extra.json', 'fr.po', 'de.po'}, matched)
        self.assertEqual(game.ED.drawing, ())


class HostileFileTests(unittest.TestCase):
    def test_a_product_name_never_becomes_a_device_id(self):
        for product in ("x'+alert(1)+'", '&lt;img src=x onerror=alert(1)&gt;', EVO + "'+alert(1)+'"):
            for device, _, _ in parser.joysticks(parser._root(layout([product]))).values():
                self.assertRegex(device, r'^[A-Za-z0-9_-]{1,64}$')

    def test_a_long_product_name_is_cut(self):
        self.assertEqual(len(devices.display_name('a' * 5000)), devices.NAME_LENGTH)

    def test_list_cards_are_bounded(self):
        fakes = {f'SCJoystick{i}::0': None for i in range(300)}
        with mock.patch('scripts.renderer.createDeviceListImage', return_value=True) as draw:
            created = web.render_list_cards({}, {}, fakes, None, True, ['Flight'])
        self.assertEqual((len(created), draw.call_count), (web._MAX_UNKNOWN_DEVICES,) * 2)
        listed = {f'SCJoystick{i}::0': 'Stick (js1)' for i in range(3)}
        self.assertEqual(len(web._catalogue_devices(fakes, listed)), 3 + web._MAX_UNKNOWN_DEVICES)


PROBE = textwrap.dedent('''
    import io, json, os, sys, types
    try:
        import wand.image  # noqa: F401
    except ImportError:
        for name in ('wand', 'wand.image', 'wand.drawing', 'wand.color', 'wand.font'):
            module = types.ModuleType(name)
            sys.modules[name] = module
            for attr in ('Image', 'Drawing', 'Color', 'Font'):
                setattr(module, attr, type(attr, (), {'__init__': lambda self, *a, **k: None}))
    sys.path.insert(0, sys.argv[1]); os.chdir(sys.argv[1])
    import app as appmod, web
    from scripts import database, renderer
    from scripts.models import Config
    draws = []
    def drawn(keys, modifiers, device, index, title, name, groups, config, public, *rest):
        draws.append(device)
        config.pathWithNameAndSuffix(name, '.jpg').write_text('x')
        return True
    renderer.createDeviceListImage = drawn
    client = appmod.app.test_client()
    out = {'label': renderer.CARD_GAME_LABEL}
    card = Config('sccard'); card.makeDir()
    card.pathWithSuffix('.binds').write_text(sys.argv[2])
    database.create_configuration(config_id='sccard', description='My sticks',
                                  display_groups=appmod.app.config['GAME'].every_group())
    page = client.get('/binds/sccard?lang=fr')
    text = page.get_data(as_text=True)
    out['pending'] = [page.status_code, len(draws), 'id="draw"' in text, 'EDRefCard' in text.split('<footer')[0],
                      '<h1>SCRefCard</h1>' in text, 'u.example/script.js' in text, 'La carte se dessine' in text]
    sent = client.post('/binds/sccard?lang=fr')
    out['post'] = [sent.status_code, sent.headers.get('Location'), len(draws)]
    ready = client.get('/binds/sccard?lang=fr').get_data(as_text=True)
    out['ready'] = [len(draws), 'id="draw"' in ready, 'u.example/script.js' in ready,
                    ready.count('method="post" action="/download/sccard/pdf')]
    del draws[:]
    flood = ('<ActionMaps profileName="f"><actionmap name="m">' + ''.join(
        '<action name="v_eject"><rebind input="js%d_button1"/></action>' % i for i in range(1, 301))
        + '</actionmap></ActionMaps>')
    client.post('/generate', data={'public': 'on', 'bindings': (io.BytesIO(flood.encode()), 'layout_f_exported.xml')})
    with database.get_db() as conn:
        out['flood'] = [len(draws),
                        conn.execute('SELECT COUNT(*) FROM unknown_device_sightings').fetchone()[0],
                        conn.execute("SELECT COUNT(*) FROM config_devices WHERE config_id LIKE 'layout%'").fetchone()[0]]
    icon = client.get('/apple-touch-icon.png').get_data()
    out['icon'] = icon == open(sys.argv[1] + '/sc/static/sc-mark-256.png', 'rb').read()
    out['elite_pages'] = [client.get(p).status_code for p in ('/transpose', '/search', '/changelog')]
    print('PROBE' + json.dumps(out))
''')


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        env = {**os.environ, 'GAME': 'sc', 'APP_ENV': 'test', 'EDREFCARD_CONFIGS_DIR': cls.tmp.name,
               'PYTHONIOENCODING': 'utf-8', 'I18N_LANGUAGES': 'en,de,fr', 'UMAMI_WEBSITE_ID': 'x',
               'UMAMI_SCRIPT_URL': 'https://u.example/script.js', 'UMAMI_DOMAINS': 'localhost'}
        done = subprocess.run([sys.executable, '-c', PROBE, str(WWW), layout(['odd stick'], [1])],
                              capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
        lines = [line for line in done.stdout.splitlines() if line.startswith('PROBE')]
        if not lines:
            raise AssertionError(done.stdout[-2000:] + done.stderr[-4000:])
        cls.out = json.loads(lines[-1][len('PROBE'):])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_opening_a_card_draws_nothing_until_the_browser_asks(self):
        # status, draws, waiting page, no EDRefCard word, own title, no tracker, in French
        self.assertEqual(self.out['pending'], [200, 0, True, False, True, False, True])
        self.assertEqual(self.out['post'], [303, '/binds/sccard?lang=fr', 1])
        self.assertEqual(self.out['ready'], [1, False, True, 2])

    def test_a_file_of_invented_sticks_is_bounded(self):
        self.assertEqual(self.out['flood'], [8, 8, 16])

    def test_the_site_stays_star_citizen(self):
        self.assertEqual(self.out['label'], 'Star Citizen')
        self.assertTrue(self.out['icon'])
        self.assertEqual(self.out['elite_pages'], [404, 404, 404])


if __name__ == '__main__':
    unittest.main()

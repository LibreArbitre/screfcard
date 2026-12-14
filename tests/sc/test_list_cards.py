"""List cards: the bindings of a controller that no card draws (vJoy, unknown sticks)."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import game
from sc import parser
from scripts import renderer

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'sc'


def _key(device, index, key, binds):
    return {'Device': device, 'DeviceIndex': str(index), 'Key': key, 'Binds': binds}


def _control(name, group, order):
    return {'Name': name, 'Group': group, 'Order': order, 'Type': 'Digital'}


class InputLabelTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(renderer.inputLabel('Joy_5'), 'Button 5')
        self.assertEqual(renderer.inputLabel('Joy_RZAxis'), 'Z rotation')
        self.assertEqual(renderer.inputLabel('Joy_UAxis'), 'Slider 1')
        self.assertEqual(renderer.inputLabel('Joy_POV1Up'), 'Hat 1 up')
        self.assertEqual(renderer.inputLabel('Neg_Joy_XAxis'), 'X axis -')
        self.assertEqual(renderer.inputLabel('Key_A'), 'A')


class EntriesTests(unittest.TestCase):
    def setUp(self):
        boost = _control('Afterburner', 'Flight', 2)
        fire = _control('Fire group 1', 'Weapons', 1)
        self.keys = {
            '1234BEAD::0::Joy_5': _key('1234BEAD', 0, 'Joy_5', {'Unmodified': {'Controls': {'a': boost}}}),
            '1234BEAD::0::Joy_7': _key('1234BEAD', 0, 'Joy_7', {'Unmodified': {'Controls': {'a': boost}}}),
            '1234BEAD::1::Joy_1': _key('1234BEAD', 1, 'Joy_1', {'Unmodified': {'Controls': {'f': fire}}}),
        }

    def test_one_line_per_input_of_an_action(self):
        entries = renderer.deviceListEntries(self.keys, {}, '1234BEAD', '0', ['Flight', 'Weapons'])
        texts = [text for text, *_ in entries]
        self.assertEqual(texts, ['Flight', 'Button 5', 'Afterburner', 'Button 7', 'Afterburner'])

    def test_each_instance_has_its_own_card(self):
        entries = renderer.deviceListEntries(self.keys, {}, '1234BEAD', '1', ['Flight', 'Weapons'])
        self.assertEqual([text for text, *_ in entries], ['Weapons', 'Button 1', 'Fire group 1'])

    def test_groups_left_out_are_not_listed(self):
        self.assertEqual(renderer.deviceListEntries(self.keys, {}, '1234BEAD', '1', ['Flight']), [])


class GameTests(unittest.TestCase):
    def test_star_citizen_only(self):
        self.assertTrue(game.SC.has('list_cards'))
        self.assertFalse(game.ED.has('list_cards'))
        self.assertEqual(game.ED.device_names('<Root/>'), {})

    def test_names_from_the_profile(self):
        xml = (FIXTURES / 'layout_19APR2025_exported.xml').read_text('utf-8')
        names = parser.device_names(xml)
        self.assertIn('vJoy Device', ' '.join(names.values()))
        self.assertTrue(all('(js' in name for key, name in names.items() if not key.startswith('SC')))
        self.assertEqual(game.SC.device_names(xml), names)


class RenderListCardsTests(unittest.TestCase):
    def test_a_card_for_each_controller_no_card_draws(self):
        import web
        devices = {'1234BEAD::0': None, '1234BEAD::1': None, 'Keyboard::0': {'Template': 'keyboard'},
                   '231D0120::0': None}
        calls = []

        def fake(physical, modifiers, device, index, title, name, groups, config, public):
            calls.append((device, index, title, name))
            return device != '231D0120'          # no binding in the chosen groups
        with mock.patch('scripts.renderer.createDeviceListImage', side_effect=fake):
            created = web.render_list_cards({}, {}, devices, SimpleNamespace(), True, ['Flight'],
                                            names={'1234BEAD::1': 'vJoy Device (js2)'})
        self.assertEqual(created, ['list-1234bead-0', 'list-1234bead-1'])
        self.assertIn(('1234BEAD', '1', 'vJoy Device (js2)', 'list-1234bead-1'), calls)
        self.assertIn(('1234BEAD', '0', 'Controller 1234BEAD', 'list-1234bead-0'), calls)

    def test_a_card_that_fails_does_not_stop_the_page(self):
        import web
        with mock.patch('scripts.renderer.createDeviceListImage', side_effect=RuntimeError('no wand')):
            self.assertEqual(web.render_list_cards({}, {}, {'X::0': None}, SimpleNamespace(), True, []), [])



class NoticeTests(unittest.TestCase):
    def test_listed_controllers_get_their_own_notice(self):
        import web
        devices = {'231D0120::0': None, 'Keyboard::0': {'Template': 'keyboard'}}
        text = web._unknown_warning('ref-1', devices, set(), {'231D0120::0': 'VKB-Sim Gladiator (js1)'})
        self.assertIn('Controller without a photo card', text)
        self.assertIn('VKB-Sim Gladiator (js1)', text)
        self.assertNotIn('not supported', text)

    def test_a_controller_left_without_a_card_keeps_the_old_notice(self):
        import web
        devices = {'231D0120::0': None, '33448390::0': None}
        text = web._unknown_warning('ref-1', devices, set(), {'231D0120::0': 'VKB-Sim Gladiator (js1)'})
        self.assertIn('Unknown controller detected', text)

    def test_the_notice_is_translated(self):
        import web
        import i18n
        import notices
        from flask import Flask, g
        from sc import site
        stored = web._unknown_warning('ref-1', {'X::0': None}, set(), {'X::0': 'vJoy Device (js1)'})
        saved = list(i18n.OVERLAYS)
        app = Flask(__name__)
        try:
            i18n.OVERLAYS[:] = [site.TRANSLATIONS]
            i18n._catalog.cache_clear()
            with app.test_request_context('/'):
                g.lang = 'fr'
                shown = str(notices.localize(stored))
        finally:
            i18n.OVERLAYS[:] = saved
            i18n._catalog.cache_clear()
        self.assertIn('Contrôleur sans carte photo', shown)
        self.assertIn('vJoy Device (js1)', shown)
        self.assertIn('ref-1', shown)


class MouseAndPadTests(unittest.TestCase):
    XML = (b'<ActionMaps><ActionProfiles profileName="t">'
           b'<options type="gamepad" instance="1" Product="Controller (Gamepad)"/>'
           b'<actionmap name="spaceship_movement">'
           b'<action name="v_afterburner"><rebind input="mo1_mouse4"/></action>'
           b'<action name="v_toggle_qdrive_engagement"><rebind input="gp1_shoulderl+dpad_down"/></action>'
           b'<action name="v_strafe_up"><rebind input="mo1_ "/></action>'
           b'</actionmap></ActionProfiles></ActionMaps>')

    def test_mouse_and_pad_inputs_are_kept(self):
        document = parser.to_binds(self.XML)
        bindings = [(b.get('Device'), b.get('Key'), [m.get('Key') for m in b])
                    for b in document.iter('Binding')]
        self.assertIn(('SCMouse', 'Text_Button 4', []), bindings)
        self.assertIn(('SCGamepad', 'Text_D-pad down', ['Text_LB']), bindings)
        self.assertEqual(renderer.inputLabel('Text_D-pad down'), 'D-pad down')

    def test_their_names(self):
        names = parser.device_names(self.XML)
        self.assertEqual(names['SCMouse::0'], 'Mouse')
        self.assertEqual(names['SCGamepad::0'], 'Controller (Gamepad)')

    def test_no_notice_and_no_report_for_them(self):
        import web
        devices = {'SCMouse::0': None, 'SCGamepad::0': None}
        self.assertEqual(web._noticed_unknown(devices, set(), game.SC.list_only), [])
        self.assertEqual(web._unknown_warning('r', devices, set(), {}, game.SC.list_only), '')


class CatalogueTests(unittest.TestCase):
    def test_a_listed_controller_is_stored_under_its_name(self):
        import web
        devices = {'231D0120::0': None, 'SCMouse::0': None, 'Keyboard::0': {'Template': 'keyboard'}}
        listed = {'231D0120::0': 'VKB-Sim Gladiator (js1)', 'SCMouse::0': 'Mouse'}
        stored = web._catalogue_devices(devices, listed, game.SC.list_only)
        self.assertEqual(stored['231D0120::0'], {'Template': 'VKB-Sim Gladiator'})
        self.assertIsNone(stored['SCMouse::0'])
        self.assertEqual(stored['Keyboard::0'], {'Template': 'keyboard'})

    def test_a_visual_keyboard_alone_is_not_an_empty_file(self):
        import inspect
        import web
        self.assertIn('not keyboard_layout_image', inspect.getsource(web.generate))



class GameOnCardTests(unittest.TestCase):
    def test_address_line(self):
        saved = renderer.CARD_GAME_LABEL
        try:
            renderer.CARD_GAME_LABEL = None
            self.assertEqual(renderer.cardUrlLine('https://x/binds/a'), 'https://x/binds/a')
            renderer.CARD_GAME_LABEL = 'Star Citizen'
            self.assertEqual(renderer.cardUrlLine('https://x/binds/a'), 'Star Citizen \u00b7 https://x/binds/a')
        finally:
            renderer.CARD_GAME_LABEL = saved

    def test_every_kind_of_card_writes_it(self):
        import inspect
        for function in (renderer.writeUrlToDrawing, renderer.createKeyboardLayoutImage,
                         renderer.createDataDrivenImage if hasattr(renderer, 'createDataDrivenImage') else None):
            if function is not None:
                self.assertIn('cardUrlLine(', inspect.getsource(function), function.__name__)
        source = inspect.getsource(renderer)
        self.assertNotIn('body=config.refcardURL()', source)


class CropTests(unittest.TestCase):
    def test_a_short_list_is_cut_below_its_last_line(self):
        import tempfile
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'card.jpg'
            img = Image.new('RGB', (3840, 2160), 'white')
            ImageDraw.Draw(img).rectangle((30, 40, 900, 900), fill='black')
            img.save(path)
            renderer._cropToContent(path)
            width, height = Image.open(path).size
            self.assertEqual(width, 3840)
            self.assertAlmostEqual(height, 980, delta=4)   # JPEG blurs the edge by a pixel

    def test_a_full_card_keeps_its_size(self):
        import tempfile
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'card.jpg'
            img = Image.new('RGB', (3840, 2160), 'white')
            ImageDraw.Draw(img).rectangle((30, 40, 900, 2150), fill='black')
            img.save(path)
            renderer._cropToContent(path)
            self.assertEqual(Image.open(path).size, (3840, 2160))


if __name__ == '__main__':
    unittest.main()

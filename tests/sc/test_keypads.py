"""Keypads that type keyboard keys (Razer Tartarus): their card needs no joystick binding."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sc import catalogue, parser
from scripts import database
from scripts.models import Errors

TARTARUS = 'Razer Tartarus V2 {022B1532-0000-0000-0000-504944564944}'
EVO = ' VKBsim Gladiator EVO R {0200231D-0000-0000-0000-504944564944}'


def card(device, *codes, **extra):
    return {'device_id': device, 'device_name': device, 'mapping_json': json.dumps(
        {'device_ids': [device], 'boxes': [{'rows': [{'joy': code} for code in codes]}], **extra})}


CARDS = [card('1532022B', 'Key_W', 'Key_LeftAlt', reads_keyboard=True), card('231D0200', 'Joy_1')]


def devices_of(products, inputs, groups=catalogue.ALL_GROUPS):
    options = ''.join(f'<options type="joystick" instance="{i}" Product="{p}"/>'
                      for i, p in enumerate(products, 1))
    actions = ''.join(f'<action name="{name}"><rebind input="{value}"/></action>' for name, value in inputs)
    xml = (f'<ActionMaps profileName="t">{options}<actionmap name="spaceship_movement">{actions}'
           '</actionmap></ActionMaps>')
    saved = database.DB_PATH
    with tempfile.TemporaryDirectory() as folder:
        database.init_db(Path(folder) / 'test.db')
        try:
            with mock.patch.object(database, 'get_published_controller_mappings', return_value=CARDS):
                return set(parser.parse('t', xml, list(groups), Errors())[2])
        finally:
            database.DB_PATH = saved


class NamedKeypadTests(unittest.TestCase):
    def test_named_and_one_of_its_keys_bound(self):
        self.assertEqual(devices_of([EVO, TARTARUS], [('v_eject', 'kb1_w')]), {'Keyboard::0', '1532022B::0'})
        self.assertEqual(devices_of([TARTARUS], [('v_eject', 'kb1_lalt+w')]), {'Keyboard::0', '1532022B::0'})

    def test_no_empty_card(self):
        self.assertEqual(devices_of([TARTARUS], [('v_eject', 'kb1_p')]), {'Keyboard::0'})
        self.assertEqual(devices_of([TARTARUS], []), set())
        # the only bound key belongs to a group the player left out
        self.assertEqual(devices_of([TARTARUS], [('v_eject', 'kb1_w')], groups=()), set())

    def test_an_ordinary_stick_still_needs_a_binding(self):
        self.assertEqual(devices_of([EVO], [('v_eject', 'kb1_w')]), {'Keyboard::0'})

    def test_a_keypad_with_a_joystick_binding_is_there_once(self):
        self.assertEqual(devices_of([TARTARUS], [('v_eject', 'js1_button1'), ('v_flightready', 'kb1_w')]),
                         {'Keyboard::0', '1532022B::0'})

    def test_no_keypad_card_no_change(self):
        with mock.patch.object(database, 'DB_PATH', None):
            self.assertEqual(parser._keypad_cards(), {})


if __name__ == '__main__':
    unittest.main()

"""/list and /devices with the controllers a Star Citizen layout names."""
import json
import tempfile
import unittest
from pathlib import Path

import game
from scripts import controller_catalogue as cc
from scripts import database
from scripts.bindingsData import supportedDevices
from scripts.device_names import legacy_name
import web

MAPPINGS = [{'device_id': '231D0204', 'device_name': 'VKB Gladiator NXT EVO Right + SEM',
             'mapping_json': json.dumps({'device_ids': ['231D0204']})}]
LISTED = {'1234BEAD::0': 'vJoy Device (js1)', '1234BEAD::1': 'vJoy Device (js2)',
          'SCJoystick3::0': 'SCJoystick3 (js3)', '231D0204::0': 'VKBsim Gladiator EVO R SEM (js1)'}


class StarCitizenListTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = database.DB_PATH
        database.init_db(Path(self.tmp.name) / 'test.db')
        keyboard = supportedDevices['Keyboard']
        for card, devices in (
                ('vjoy', {'1234BEAD::0': None, '1234BEAD::1': None, 'SCMouse::0': None, 'Keyboard::0': keyboard}),
                ('nameless', {'SCJoystick3::0': None}),
                ('pad', {'SCMouse::0': None, 'SCGamepad::0': None}),
                ('stick', {'T16000M::0': supportedDevices['T16000M'], 'T16000M::1': supportedDevices['T16000M']}),
                # sent before the photo card of this stick was published
                ('photo-later', {'231D0204::0': None})):
            listed = {key: name for key, name in LISTED.items() if key in devices}
            database.create_configuration(
                config_id=card, description=card, display_groups=['Flight'],
                devices=web._catalogue_devices(devices, listed, game.SC.list_only))
        self.all = cc.catalogue(supportedDevices, legacy_name, MAPPINGS)

    def tearDown(self):
        database.DB_PATH = self.saved
        self.tmp.cleanup()

    def shown(self):
        lookup = cc.device_lookup(self.all)
        return {row['id']: cc.names_of(row['device_pairs'], lookup, web._home_device_names(MAPPINGS))
                for row in database.list_configurations()[0]}

    def search(self, text):
        rows, _total = database.list_configurations(search=text, search_controllers=cc.matching(self.all, text))
        return {row['id'] for row in rows}

    def test_names_shown(self):
        self.assertEqual(self.shown(), {
            'vjoy': ['vJoy Device', 'Keyboard'],     # the mouse and the gamepad are never named
            'nameless': ['SCJoystick3'],
            'pad': [],
            'stick': ['Thrustmaster T.16000M'],
            'photo-later': ['VKB Gladiator NXT EVO Right + SEM']})

    def test_search_finds_the_name_shown_and_the_name_of_the_layout(self):
        self.assertEqual(self.search('vJoy'), {'vjoy'})
        self.assertEqual(self.search('T.16000M'), {'stick'})
        self.assertEqual(self.search('vkb evo right'), {'photo-later'})
        self.assertEqual(self.search('VKBsim'), {'photo-later'})

    def test_the_counts_are_the_cards_of_the_filter(self):
        counts = cc.count_cards(database.public_card_devices(), self.all)
        self.assertEqual(counts['photo:231D0204'], 1)
        self.assertEqual(counts['T16000M'], 1)       # two sticks of one model, one card
        for controller in self.all:
            _rows, total = database.list_configurations(controllers=[controller])
            self.assertEqual(counts[controller.value], total, controller.value)


if __name__ == '__main__':
    unittest.main()

"""Elite Dangerous bindings converted to a Star Citizen layout (www/sc/convert.py)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from lxml import etree

from sc import catalogue, convert, devices, inputs, parser
from scripts.controlsData import controls

ROOT = Path(__file__).resolve().parents[2]
WWW = ROOT / 'www'
SC_FIXTURES = ROOT / 'tests' / 'fixtures' / 'sc'
ELITE_PRESETS = sorted((ROOT / 'bindings' / 'Defaults 3.3').glob('*.binds'))

# A setup like the maintainer's: one VIRPIL stick (334444B0), a French keyboard.
AEROMAX = '''<?xml version="1.0" encoding="UTF-8" ?>
<Root PresetName="Custom" MajorVersion="4" MinorVersion="2">
    <KeyboardLayout>fr-FR</KeyboardLayout>
    <YawAxisRaw><Binding Device="334444B0" Key="Joy_ZAxis" /><Inverted Value="0" /></YawAxisRaw>
    <RollAxisRaw><Binding Device="334444B0" Key="Joy_XAxis" /><Inverted Value="1" /></RollAxisRaw>
    <PitchAxisRaw><Binding Device="334444B0" Key="Joy_YAxis" /><Inverted Value="1" /></PitchAxisRaw>
    <ThrottleAxis><Binding Device="334444B0" Key="Joy_UAxis" /><Inverted Value="0" /></ThrottleAxis>
    <ThrottleRange Value="Bindings_ThrottleForewardOnly" />
    <YawLeftButton><Primary Device="Keyboard" Key="Key_Q" /><Secondary Device="{NoDevice}" Key="" /></YawLeftButton>
    <ForwardKey><Primary Device="Keyboard" Key="Key_Z" /><Secondary Device="{NoDevice}" Key="" /></ForwardKey>
    <UseBoostJuice><Primary Device="Keyboard" Key="Key_Tab" /><Secondary Device="334444B0" Key="Joy_4" /></UseBoostJuice>
    <HyperSuperCombination><Primary Device="Keyboard" Key="Key_J" /><Secondary Device="334444B0" Key="Joy_31" /></HyperSuperCombination>
    <Supercruise><Primary Device="Keyboard" Key="Key_F2" /><Secondary Device="{NoDevice}" Key="" /></Supercruise>
    <PrimaryFire><Primary Device="Mouse" Key="Mouse_1" /><Secondary Device="334444B0" Key="Joy_1" /></PrimaryFire>
    <CycleFireGroupNext><Primary Device="334444B0" Key="Joy_9" /><Secondary Device="334444B0" Key="Joy_5" /></CycleFireGroupNext>
    <UpThrustButton><Primary Device="334444B0" Key="Joy_POV1Up" /><Secondary Device="{NoDevice}" Key="" /></UpThrustButton>
    <LandingGearToggle>
        <Primary Device="334444B0" Key="Joy_7"><Modifier Device="334444B0" Key="Joy_2" /></Primary>
        <Secondary Device="Keyboard" Key="Key_L"><Modifier Device="Keyboard" Key="Key_LeftControl" /></Secondary>
    </LandingGearToggle>
    <ShipSpotLightToggle><Primary Device="334444B0" Key="Neg_Joy_RXAxis" /><Secondary Device="{NoDevice}" Key="" /></ShipSpotLightToggle>
    <LateralThrust_Landing><Binding Device="334444B0" Key="Joy_ZAxis" /><Inverted Value="0" /></LateralThrust_Landing>
    <SteeringAxis><Binding Device="334444B0" Key="Joy_XAxis" /><Inverted Value="0" /></SteeringAxis>
    <SelectTarget><Primary Device="GamePad" Key="Pad_A" /><Secondary Device="{NoDevice}" Key="" /></SelectTarget>
    <MouseReset><Primary Device="{NoDevice}" Key="" /><Secondary Device="{NoDevice}" Key="" /></MouseReset>
</Root>
'''

# Two sticks of the same model, a throttle Elite names by a word
DUAL = '''<Root PresetName="Dual">
    <PitchAxisRaw><Binding Device="231D0200" DeviceIndex="1" Key="Joy_YAxis" /><Inverted Value="0" /></PitchAxisRaw>
    <RollAxisRaw><Binding Device="231D0200" Key="Joy_XAxis" /><Inverted Value="0" /></RollAxisRaw>
    <ThrottleAxis><Binding Device="T16000MTHROTTLE" Key="Joy_ZAxis" /><Inverted Value="1" /></ThrottleAxis>
    <AheadThrust><Binding Device="231D0200" Key="Joy_YAxis" /><Inverted Value="0" /></AheadThrust>
    <PrimaryFire><Primary Device="231D0200" DeviceIndex="1" Key="Joy_1" /><Secondary Device="NoSuchStick" Key="Joy_3" /></PrimaryFire>
    <SecondaryFire><Primary Device="NoSuchStick" Key="Joy_2" /><Secondary Device="{NoDevice}" Key="" /></SecondaryFire>
</Root>
'''


# A stick, and a Razer Tartarus V2 for which Elite wrote its default joystick bindings
KEYPAD = '''<Root PresetName="Keypad">
    <PitchAxisRaw><Binding Device="1532022B" Key="Joy_YAxis" /><Inverted Value="0" /></PitchAxisRaw>
    <RollAxisRaw><Binding Device="334444B0" Key="Joy_XAxis" /><Inverted Value="0" /></RollAxisRaw>
    <PrimaryFire><Primary Device="1532022B" Key="Joy_1" /><Secondary Device="334444B0" Key="Joy_4" /></PrimaryFire>
    <ToggleCargoScoop><Primary Device="1532022B" Key="Joy_9" /><Secondary Device="{NoDevice}" Key="" /></ToggleCargoScoop>
    <UseBoostJuice><Primary Device="Keyboard" Key="Key_Tab" /><Secondary Device="{NoDevice}" Key="" /></UseBoostJuice>
</Root>
'''


def _by(entries, command):
    return [e for e in entries if e['command'] == command]


def _rebinds(xml):
    """{action: [input, ...]} of a layout."""
    root = etree.fromstring(xml.encode('utf-8'))
    return {action.get('name'): [r.get('input') for r in action.iter('rebind')]
            for action in root.iter('action')}


class TableTests(unittest.TestCase):
    def setUp(self):
        self.table = convert.table()

    def test_every_command_and_action_exists(self):
        known = catalogue.catalogue()
        for command, rule in self.table['commands'].items():
            self.assertIn(command, controls, command)
            for target in (rule, rule.get('forward_only', {})):
                if 'action' in target:
                    self.assertIn(target['action'], known, command)
            if 'note' in rule:
                self.assertIn(rule['note'], self.table['notes'], command)

    def test_an_axis_becomes_an_axis(self):
        known = catalogue.catalogue()
        for command, rule in self.table['commands'].items():
            analogue = controls[command]['Type'] == 'Analogue'
            if analogue:
                self.assertEqual(known[rule['action']]['Type'], 'Analogue', command)
            if rule.get('option'):
                self.assertTrue(analogue, command)
                self.assertIn(rule['sense'], ('same', 'opposite'), command)

    def test_landing_and_alternate_controls_are_never_converted(self):
        for command in controls:
            if convert.is_context_override(command):
                self.assertNotIn(command, self.table['commands'])
        self.assertTrue(convert.is_context_override('LateralThrust_Landing'))
        self.assertTrue(convert.is_context_override('YawAxisAlternate'))
        self.assertFalse(convert.is_context_override('LandingGearToggle'))

    def test_notes_are_all_used(self):
        used = {rule.get('note') for rule in self.table['commands'].values()}
        self.assertEqual(set(self.table['notes']), used - {None})


class InputTests(unittest.TestCase):
    def test_joystick_inputs_are_the_reverse_of_the_reader(self):
        for name in ('button1', 'button47', 'x', 'y', 'z', 'rotx', 'roty', 'rotz', 'slider1', 'slider2',
                     'hat1_up', 'hat2_left', 'hat1_down', 'hat1_right'):
            self.assertEqual(convert.joystick_input(inputs.joystick_key(name)), name)
        self.assertIsNone(convert.joystick_input('Joy_Whatever'))

    def test_keys_of_a_us_keyboard(self):
        for name in ('a', 'z', '0', 'f1', 'f12', 'np_5', 'np_enter', 'space', 'lctrl', 'up', 'pgdn',
                     'backslash', 'semicolon', 'grave'):
            self.assertEqual(convert.keyboard_input(inputs.keyboard_key(name)), name)
        self.assertIsNone(convert.keyboard_input('Key_é'))

    def test_a_french_keyboard_keeps_the_physical_key(self):
        french = {'Key_Z': 'w', 'Key_Q': 'a', 'Key_S': 's', 'Key_D': 'd', 'Key_A': 'q', 'Key_W': 'z',
                  'Key_M': 'semicolon', 'Key_Comma': 'm', 'Key_Ampersand': '1', 'Key_à': '0',
                  'Key_RightParenthesis': 'minus', 'Key_SuperscriptTwo': 'grave',
                  'Key_Space': 'space', 'Key_F5': 'f5', 'Key_Numpad_3': 'np_3', 'Key_LeftShift': 'lshift',
                  'Key_UpArrow': 'up'}
        for key, name in french.items():
            self.assertEqual(convert.keyboard_input(key, 'fr-FR'), name, key)
        # the key next to the left Shift has no US name
        self.assertIsNone(convert.keyboard_input('Key_LessThan', 'fr-FR'))
        # the key left of Enter is the US backslash key
        self.assertEqual(convert.keyboard_input('Key_Asterisk', 'fr-FR'), 'backslash')

    def test_a_german_keyboard_swaps_y_and_z(self):
        self.assertEqual(convert.keyboard_input('Key_Z', 'de-DE'), 'y')
        self.assertEqual(convert.keyboard_input('Key_Y', 'de-DE'), 'z')
        self.assertEqual(convert.keyboard_input('Key_A', 'de-DE'), 'a')

    def test_an_unknown_layout_goes_by_name(self):
        self.assertEqual(convert.keyboard_input('Key_Q', 'es-ES'), 'q')


class DeviceTests(unittest.TestCase):
    def test_ids(self):
        self.assertEqual(convert.vendor_product('334444b0'), '334444B0')
        self.assertEqual(convert.vendor_product('T16000M'), '044FB10A')
        self.assertEqual(convert.vendor_product('T16000MTHROTTLE'), '044FB687')
        self.assertIsNone(convert.vendor_product('NoSuchStick'))

    def test_product_reads_back_as_the_same_device(self):
        self.assertEqual(convert.product_name('VPC Stick', '334444B0'),
                         'VPC Stick {44B03344-0000-0000-0000-504944564944}')
        for device in ('334444B0', '231D0200', 'T16000M', 'T16000MTHROTTLE'):
            product = convert.product_name('Stick', convert.vendor_product(device))
            self.assertEqual(devices.device_id(product), device)

    def test_elite_names_have_ids(self):
        # Elite's own table (bindings/Defaults 3.3/DeviceMappings.xml)
        for name in ('SaitekX52', 'ThrustMasterWarthogJoystick', 'SaitekX56Throttle'):
            self.assertRegex(convert.vendor_product(name) or '', r'^[0-9A-F]{8}$', name)


class ConversionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = convert.convert(AEROMAX)
        cls.report = cls.result.report
        cls.rebinds = _rebinds(cls.result.xml)

    def test_not_a_bindings_file(self):
        for text in ('', 'hello', '<a/>', '<Root/>', (SC_FIXTURES / 'layout_VirpilOCT25_exported.xml').read_text('utf-8')):
            with self.assertRaises(convert.NotBindings):
                convert.convert(text)

    def test_the_layout_is_one_the_site_reads(self):
        self.assertTrue(parser.is_layout(self.result.xml))
        self.assertEqual(parser.profile_name(self.result.xml), 'Elite_Custom')
        self.assertEqual(parser.unknown_actions(parser.to_binds(self.result.xml)), [])

    def test_stick_and_product(self):
        (stick,) = self.report['joysticks']
        self.assertEqual((stick['instance'], stick['device'], stick['index']), (1, '334444B0', 0))
        self.assertIn('{44B03344-0000-0000-0000-504944564944}', stick['product'])
        self.assertIn(f'Product="{stick["product"]}"', self.result.xml)

    def test_axes_buttons_hats(self):
        self.assertEqual(self.rebinds['v_yaw'], ['js1_z'])
        self.assertEqual(self.rebinds['v_roll'], ['js1_x'])
        self.assertEqual(self.rebinds['v_pitch'], ['js1_y'])
        self.assertEqual(self.rebinds['v_strafe_up'], ['js1_hat1_up'])
        self.assertCountEqual(self.rebinds['v_afterburner'], ['kb1_tab', 'js1_button4'])
        self.assertCountEqual(self.rebinds['v_weapon_preset_fire_guns0'], ['mo1_mouse1', 'js1_button1'])

    def test_forward_only_throttle(self):
        self.assertTrue(self.report['forward_only'])
        self.assertIn('js1_slider1', self.rebinds['v_strafe_forward'])
        self.assertNotIn('v_strafe_longitudinal', self.rebinds)
        self.assertTrue(self.report['has_sliders'])

    def test_keyboard_by_place(self):
        self.assertEqual(self.rebinds['v_yaw_left'], ['kb1_a'])           # Q on a French keyboard
        self.assertIn('kb1_w', self.rebinds['v_strafe_forward'])          # Z on a French keyboard
        self.assertTrue(self.report['keyboard_by_place'])

    def test_inversion(self):
        # Elite's pitch flag means the contrary in Star Citizen, the others the same
        (stick,) = self.report['joysticks']
        self.assertEqual(stick['invert'], ['flight_move_roll'])
        root = etree.fromstring(self.result.xml.encode('utf-8'))
        options = root.find("options[@type='joystick']")
        self.assertEqual([(child.tag, child.get('invert')) for child in options], [('flight_move_roll', '1')])
        self.assertFalse(_by(self.report['converted'], 'PitchAxisRaw')[0]['inverted'])
        plain = convert.convert(AEROMAX.replace('Key="Joy_YAxis" /><Inverted Value="1" />',
                                                'Key="Joy_YAxis" /><Inverted Value="0" />'))
        self.assertIn('flight_move_pitch', plain.report['joysticks'][0]['invert'])

    def test_keyboard_modifier_is_kept_and_stick_modifier_is_not(self):
        self.assertEqual(self.rebinds['v_toggle_landing_system'], ['kb1_lctrl+l'])
        (todo,) = _by(self.report['todo'], 'LandingGearToggle')
        self.assertEqual(todo['reason'], convert.MODIFIER)
        self.assertEqual(todo['input'], 'Button 2 + Button 7')

    def test_what_is_left_to_bind_says_why(self):
        reasons = {e['command']: e['reason'] for e in self.report['todo']}
        self.assertEqual(reasons['Supercruise'], convert.SAME_ACTION)       # the FSD key took the quantum drive
        self.assertEqual(reasons['CycleFireGroupNext'], convert.SLOT_TAKEN)  # second joystick button
        self.assertEqual(reasons['ShipSpotLightToggle'], convert.HALF_AXIS)
        self.assertEqual(reasons['SelectTarget'], convert.GAMEPAD)
        self.assertEqual(self.rebinds['v_weapon_preset_next'], ['js1_button9'])
        self.assertNotIn('v_lights', self.rebinds)

    def test_no_equivalent_is_listed_not_guessed(self):
        none = {e['command']: e['reason'] for e in self.report['none']}
        self.assertEqual(none, {'LateralThrust_Landing': convert.CONTEXT, 'SteeringAxis': convert.NO_EQUIVALENT})
        # the landing override shares its axis with yaw: one action only on that axis
        self.assertEqual([a for a, bound in self.rebinds.items() if 'js1_z' in bound], ['v_yaw'])
        self.assertEqual(self.report['shared'], {})

    def test_every_bound_command_is_accounted_for(self):
        root = etree.fromstring(AEROMAX.encode('utf-8'))
        bound = sum(1 for element in root for slot in ('Binding', 'Primary', 'Secondary')
                    if element.find(slot) is not None and element.find(slot).get('Key'))
        self.assertEqual(len(self.report['converted']) + len(self.report['todo']) + len(self.report['none']),
                         bound)

    def test_without_keyboard(self):
        result = convert.convert(AEROMAX, keyboard=False)
        flat = [i for bound in _rebinds(result.xml).values() for i in bound]
        self.assertTrue(flat)
        self.assertTrue(all(i.startswith('js1_') for i in flat), flat)
        self.assertEqual(result.report['keyboard_left_out'], 7)
        self.assertFalse(result.report['has_keys'])

    def test_profile_name(self):
        self.assertEqual(convert.convert(AEROMAX, profile_name='Mon profil / <été>').report['profile'],
                         'Mon_profil_t')
        self.assertEqual(convert.clean_profile_name(''), 'Elite_Dangerous')

    def test_the_report_is_json(self):
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)


class KeypadTests(unittest.TestCase):
    def test_without_it_the_keypad_takes_the_first_stick(self):
        report = convert.convert(KEYPAD).report
        self.assertEqual([j['device'] for j in report['joysticks']], ['1532022B', '334444B0'])

    def test_a_keypad_without_joystick_leaves_js1_and_its_actions_to_the_stick(self):
        result = convert.convert(KEYPAD, keypads={'1532022b'}, namer={'1532022B': 'Razer Tartarus V2'}.get)
        self.assertEqual([(j['instance'], j['device']) for j in result.report['joysticks']], [(1, '334444B0')])
        flat = {i for bound in _rebinds(result.xml).values() for i in bound}
        self.assertEqual(flat, {'js1_x', 'js1_button4', 'kb1_tab'})   # the keys it types are kept
        self.assertNotIn('Tartarus', result.xml)
        self.assertEqual(result.report['keypads_left_out'], [{'name': 'Razer Tartarus V2', 'binds': 3}])
        self.assertFalse(_by(result.report['todo'], 'PrimaryFire'))

    def test_a_keypad_with_a_joystick_comes_after_the_real_stick(self):
        result = convert.convert(KEYPAD.replace('1532022B', '15320244'), last={'15320244'})
        self.assertEqual([(j['instance'], j['device']) for j in result.report['joysticks']],
                         [(1, '334444B0'), (2, '15320244')])
        flat = {i for bound in _rebinds(result.xml).values() for i in bound}
        # its axis and its button 9 are kept, the trigger goes to the real stick
        self.assertEqual(flat - {'js2_button9'}, {'js1_x', 'js1_button4', 'js2_y', 'kb1_tab'})
        self.assertEqual([e['reason'] for e in _by(result.report['todo'], 'PrimaryFire')], ['slot_taken'])

    def test_alone_it_is_the_first_stick(self):
        alone = '<Root><PrimaryFire><Primary Device="15320244" Key="Joy_1" /></PrimaryFire></Root>'
        self.assertEqual(list(_rebinds(convert.convert(alone, last={'15320244'}).xml).values()), [['js1_button1']])

    def test_no_keypad_no_mention(self):
        self.assertEqual(convert.convert(AEROMAX, keypads={'1532022B'}).report['keypads_left_out'], [])


class TwoSticksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = convert.convert(DUAL, namer=lambda device: {'231D0200': 'Gladiator EVO R'}.get(device))
        cls.report = cls.result.report
        cls.rebinds = _rebinds(cls.result.xml)

    def test_same_model_twice_keeps_elites_order(self):
        sticks = [(s['instance'], s['device'], s['index']) for s in self.report['joysticks']]
        self.assertEqual(sticks, [(1, '231D0200', 0), (2, '231D0200', 1), (3, 'T16000MTHROTTLE', 0),
                                  (4, 'NoSuchStick', 0)])
        self.assertEqual(self.rebinds['v_pitch'], ['js2_y'])
        self.assertEqual(self.rebinds['v_roll'], ['js1_x'])

    def test_names_and_unknown_ids(self):
        products = [s['product'] for s in self.report['joysticks']]
        self.assertEqual(products[0], 'Gladiator EVO R {0200231D-0000-0000-0000-504944564944}')
        self.assertEqual(products[3], 'NoSuchStick')
        self.assertIsNone(self.report['joysticks'][3]['vid_pid'])

    def test_full_range_throttle_takes_the_longitudinal_axis(self):
        self.assertFalse(self.report['forward_only'])
        self.assertEqual(self.rebinds['v_strafe_longitudinal'], ['js3_z'])
        self.assertEqual(self.report['joysticks'][2]['invert'], ['flight_strafe_longitudinal'])
        self.assertEqual(_by(self.report['todo'], 'AheadThrust')[0]['reason'], convert.SAME_ACTION)

    def test_read_back(self):
        back = parser.joysticks(etree.fromstring(self.result.xml.encode('utf-8')))
        self.assertEqual({n: (device, index) for n, (device, index, _) in back.items()},
                         {1: ('231D0200', 0), 2: ('231D0200', 1), 3: ('T16000MTHROTTLE', 0),
                          4: ('SCJoystick4', 0)})


def _read_back(xml):
    """{(action, device, index, key, modifier keys)} of a layout, as the site reads it."""
    found = set()
    for element in parser.to_binds(xml):
        for binding in element:
            modifiers = tuple(m.get('Key') for m in binding.findall('Modifier'))
            found.add((element.tag, binding.get('Device'), int(binding.get('DeviceIndex')),
                       binding.get('Key'), modifiers))
    return found


class RoundTripTests(unittest.TestCase):
    """The layout written, read back by sc.parser, gives the devices and keys
    of the bindings file."""

    def _expected(self, report, layout):
        sticks = {(s['device'], s['index']): s for s in report['joysticks']}
        expected = set()
        for entry in report['converted']:
            device, index, key, modifiers = entry['source']
            if device == 'Keyboard':
                def us(name):
                    return inputs.keyboard_key(convert.keyboard_input(name, layout))
                expected.add((entry['action'], 'Keyboard', 0, us(key), tuple(us(m) for m in modifiers)))
            elif device == 'Mouse':
                name = entry['sc_input'].removeprefix('mo1_')
                expected.add((entry['action'], parser.MOUSE, 0, inputs.mouse_key(name), ()))
            else:
                stick = sticks[(device, index)]
                read = devices.device_id(stick['product']) or f"SCJoystick{stick['instance']}"
                # the same hardware, by Elite's name for it or by its ids
                self.assertIn(read, (device, stick['vid_pid'], f"SCJoystick{stick['instance']}"))
                same_model = [s for s in report['joysticks']
                              if (devices.device_id(s['product']) or '') == read]
                rank = same_model.index(stick) if stick in same_model else 0
                expected.add((entry['action'], read, rank, key, ()))
        return expected

    def _check(self, text):
        result = convert.convert(text)
        layout = result.report['keyboard_layout']
        self.assertEqual(_read_back(result.xml), self._expected(result.report, layout))
        return result

    def test_synthetic_files(self):
        self._check(AEROMAX)
        self._check(DUAL)

    def test_us_keys_and_joystick_inputs_come_back_identical(self):
        text = AEROMAX.replace('fr-FR', 'en-US')
        result = convert.convert(text)
        back = _read_back(result.xml)
        for entry in result.report['converted']:
            device, index, key, modifiers = entry['source']
            if device in ('Keyboard', '334444B0'):
                self.assertIn((entry['action'], device, index, key, tuple(modifiers)), back)

    def test_elites_own_presets(self):
        self.assertGreater(len(ELITE_PRESETS), 20)
        converted = 0
        for path in ELITE_PRESETS:
            text = path.read_text('utf-8')
            try:
                result = self._check(text)
            except convert.NotBindings:
                self.assertEqual(path.name, 'Empty.binds')
                continue
            converted += len(result.report['converted'])
            root = etree.fromstring(text.encode('utf-8'))
            bound = sum(1 for element in root for slot in ('Binding', 'Primary', 'Secondary')
                        if element.find(slot) is not None and element.find(slot).get('Key')
                        and element.find(slot).get('Device') != '{NoDevice}')
            report = result.report
            self.assertEqual(len(report['converted']) + len(report['todo']) + len(report['none']), bound,
                             path.name)
        self.assertGreater(converted, 500)

    def test_hotas_presets_fly(self):
        for name in ('T16000MHOTAS', 'SaitekX52', 'ThrustMasterHOTASWarthog', 'SaitekX56'):
            result = convert.convert((ROOT / 'bindings' / 'Defaults 3.3' / f'{name}.binds').read_text('utf-8'))
            rebinds = _rebinds(result.xml)
            for action in ('v_pitch', 'v_roll'):
                self.assertTrue(any(i.startswith('js') for i in rebinds.get(action, [])), (name, action))
            self.assertTrue(all(s['vid_pid'] for s in result.report['joysticks']), name)


class RealLayoutTests(unittest.TestCase):
    """Against the game's own exports (tests/fixtures/sc)."""

    def test_inputs_of_real_layouts_convert_back_to_themselves(self):
        checked = 0
        for path in sorted(SC_FIXTURES.glob('*.xml')):
            root = etree.fromstring(path.read_bytes())
            for rebind in root.iter('rebind'):
                split = inputs.split_input(rebind.get('input'))
                if split is None:
                    continue
                kind, _, parts = split
                if kind == 'js':
                    back = [convert.joystick_input(inputs.joystick_key(p) or '') for p in parts]
                elif kind == 'kb':
                    if any(p.startswith('mouse') for p in parts):
                        continue
                    back = [convert.keyboard_input(inputs.keyboard_key(p) or '') for p in parts]
                else:
                    continue
                self.assertEqual(back, parts, f'{path.name}: {rebind.get("input")}')
                checked += 1
        self.assertGreater(checked, 450)

    def test_products_of_real_layouts_convert_back_to_themselves(self):
        for path in sorted(SC_FIXTURES.glob('*.xml')):
            root = etree.fromstring(path.read_bytes())
            for option in root.iter('options'):
                if option.get('type') != 'joystick':
                    continue
                product = option.get('Product')
                device = devices.device_id(product)
                rebuilt = convert.product_name(devices.display_name(product), convert.vendor_product(device))
                self.assertEqual(devices.device_id(rebuilt), device, product)
                self.assertEqual(devices.vendor_product(rebuilt), devices.vendor_product(product))

    def test_the_layout_has_the_shape_of_an_export(self):
        def shape(root):
            found = set()
            for element in root.iter():
                path = '/'.join([a.tag for a in reversed(list(element.iterancestors()))] + [element.tag])
                path = re.sub(r'/(flight|mgv|fps|turret)\w+$', '/<tuning>', path)
                found.add((path, tuple(sorted(element.attrib))))
            return found

        real = set()
        for path in sorted(SC_FIXTURES.glob('*.xml')):
            real |= shape(etree.fromstring(path.read_bytes()))
        for text in (AEROMAX, DUAL):
            ours = shape(etree.fromstring(convert.convert(text).xml.encode('utf-8')))
            self.assertEqual(ours - real, set())

    def test_one_joystick_binding_per_action_like_the_game(self):
        for path in ELITE_PRESETS:
            try:
                rebinds = _rebinds(convert.convert(path.read_text('utf-8')).xml)
            except convert.NotBindings:
                continue
            for action, bound in rebinds.items():
                self.assertLessEqual(sum(i.startswith('js') for i in bound), 1, (path.name, action))
                self.assertLessEqual(sum(i.startswith(('kb', 'mo')) for i in bound), 1, (path.name, action))


# The pages, in a child process: importing the application initialises a
# database and fixes the game for the interpreter.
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
    www, preset = sys.argv[1], sys.argv[2]
    sys.path.insert(0, www)
    os.chdir(www)
    import app as appmod
    from scripts.models import Config
    from sc import parser

    def post(client, data, name='T16000MHOTAS.binds', **fields):
        form = {'bindings': (io.BytesIO(data), name), **fields}
        return client.post('/convert', data=form, content_type='multipart/form-data')

    out = {}
    client = appmod.app.test_client()
    page = client.get('/convert')
    out['form'] = [page.status_code, 'name="bindings"' in page.text, 'Elite Dangerous' in page.text,
                   '<title>Convert Elite Dangerous bindings to Star Citizen' in page.text,
                   # the keyboard box is there, and off unless the player ticks it
                   'name="keyboard">' in page.text and 'name="keyboard" checked' not in page.text]
    out['home_link'] = 'href="/convert"' in client.get('/').text
    data = open(preset, 'rb').read()
    sent = post(client, data, keyboard='on', profile='My HOTAS')
    out['sent'] = [sent.status_code, sent.headers.get('Location')]
    run_id = (sent.headers.get('Location') or '').rsplit('/', 1)[-1]
    result = client.get(sent.headers.get('Location') or '/nope')
    out['result'] = [result.status_code, result.headers.get('X-Robots-Tag'),
                     'download="layout_My_HOTAS_exported.xml"' in result.text,
                     'js1_y' in result.text, 'Elite Dangerous command' in result.text,
                     f'/configs/{run_id[:2]}/{run_id}.binds' in result.text]
    stored = Config(run_id).pathWithSuffix('.binds').read_text('utf-8')
    out['stored'] = [parser.is_layout(stored), parser.profile_name(stored),
                     Config(run_id).pathWithNameAndSuffix('elite', '.xml').read_bytes() == data,
                     sorted(p.name for p in Config(run_id).ownedFiles())]
    from scripts import database
    row = database.get_configuration(run_id)
    out['card'] = [bool(row), bool(row and row['is_public']), client.get(f'/binds/{run_id}').status_code]
    out['served'] = [client.get(f'/configs/{run_id[:2]}/{run_id}-convert.json').status_code,
                     client.get(f'/configs/{run_id[:2]}/{run_id}-elite.xml').status_code]
    out['no_keyboard'] = 'kb1_' in client.get(post(client, data).headers['Location']).text
    out['bad'] = [post(client, b'<a/>').status_code, post(client, data, name='x.xml').status_code,
                  post(client, b'x' * 600000).status_code, client.post('/convert').status_code,
                  post(client, b'<Root><MouseReset><Primary Device="Keyboard" Key="Key_A"/></MouseReset></Root>').status_code]
    def keypad_card(device, name, *codes):
        return {'id': 1, 'device_id': device, 'device_name': name, 'mapping_json': json.dumps(
            {'device_ids': [device], 'reads_keyboard': True, 'boxes': [{'rows': [{'joy': c} for c in codes]}]})}
    published = database.get_published_controller_mappings
    database.get_published_controller_mappings = lambda *a, **kw: [
        keypad_card('1532022B', 'Razer Tartarus V2', 'Key_1'),
        keypad_card('15320244', 'Razer Tartarus Pro', 'Key_1', 'Joy_1')]
    from sc import convert_site
    out['keypads'] = [sorted(ids) for ids in convert_site._keypads()]
    keypad = client.get(post(client, sys.argv[3].encode()).headers['Location']).text
    out['keypad_page'] = ['this keypad types keyboard keys' in keypad, 'js1_button4' in keypad, 'js2_' in keypad]
    database.get_published_controller_mappings = published
    # its images gone (new release, cleaned cache): the page asks for them, once
    import web
    drawn = []
    web.generate_legacy_images = lambda k, m, d, config, *a, **kw: (drawn.append(1), (
        config.pathWithNameAndSuffix('t16000m', '.jpg').write_text('x'), (['T16000M::0'], []))[1])[1]
    web.render_data_driven = lambda *a, **kw: ([], set())
    web.render_list_cards = lambda *a, **kw: []
    web.appendKeyboardImage = lambda *a, **kw: None
    Config(run_id).pathWithNameAndSuffix('render', '.json').unlink(missing_ok=True)
    address = f'/convert/{run_id}'
    waiting = client.get(address)
    before = len(drawn)
    asked = client.post(address)
    ready = client.get(address)
    out['pending'] = [waiting.status_code, 'id="draw"' in waiting.text, 'js1_y' in waiting.text, before,
                      asked.status_code, asked.headers.get('Location') == address, len(drawn),
                      'id="draw"' in ready.text, f'{run_id}-t16000m.jpg' in ready.text]
    out['missing'] = [client.get('/convert/nope').status_code, client.get('/convert/..%2Fx').status_code]
    print('RESULT ' + json.dumps(out))
''')


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            env = {**os.environ, 'GAME': 'sc', 'EDREFCARD_CONFIGS_DIR': folder, 'APP_ENV': 'development',
                   'PYTHONIOENCODING': 'utf-8'}
            for name in ('ACCESS_TOKEN', 'I18N_LANGUAGES', 'APP_URL'):
                env.pop(name, None)
            preset = ROOT / 'bindings' / 'Defaults 3.3' / 'T16000MHOTAS.binds'
            done = subprocess.run([sys.executable, '-c', PROBE, str(WWW), str(preset), KEYPAD], env=env,
                                  capture_output=True, text=True, encoding='utf-8', errors='replace',
                                  timeout=180)
        lines = [line for line in done.stdout.splitlines() if line.startswith('RESULT ')]
        if not lines:
            raise AssertionError(f'probe failed:\n{done.stdout[-2000:]}\n{done.stderr[-4000:]}')
        cls.out = json.loads(lines[-1][len('RESULT '):])

    def test_form(self):
        self.assertEqual(self.out['form'], [200, True, True, True, True])
        self.assertTrue(self.out['home_link'])

    def test_conversion_goes_through_the_ordinary_upload(self):
        status, location = self.out['sent']
        self.assertEqual(status, 303)
        self.assertRegex(location, r'^/convert/t16000mhotas-sc')
        self.assertEqual(self.out['result'], [200, 'noindex', True, True, True, True])
        is_layout, profile, kept, files = self.out['stored']
        self.assertTrue(is_layout)
        self.assertEqual(profile, 'My_HOTAS')
        self.assertTrue(kept)
        run_id = location.rsplit('/', 1)[-1]
        self.assertIn(f'{run_id}-convert.json', files)
        self.assertIn(f'{run_id}-elite.xml', files)   # deleted with the card

    def test_missing_images_are_asked_for_by_the_page(self):
        self.assertEqual(self.out['pending'], [200, True, True, 0, 303, True, 1, False, True])

    def test_the_card_exists_and_is_unlisted(self):
        self.assertEqual(self.out['card'], [True, False, 200])

    def test_report_and_source_are_not_served(self):
        self.assertEqual(self.out['served'], [404, 404])

    def test_keyboard_left_out_unless_ticked(self):
        self.assertFalse(self.out['no_keyboard'])

    def test_a_keypad_that_types_keys_is_left_out_and_said_so(self):
        self.assertEqual(self.out['keypads'], [['1532022B'], ['15320244']])   # the Pro has a joystick of its own
        self.assertEqual(self.out['keypad_page'], [True, True, False])

    def test_refusals(self):
        self.assertEqual(self.out['bad'], [400, 400, 400, 400, 400])
        self.assertEqual(self.out['missing'], [404, 404])


class ConcurrentRequestTests(unittest.TestCase):
    def test_a_card_rendered_for_another_visitor_is_not_taken(self):
        # A worker answers several requests at once, and Flask signals them all.
        import threading

        from flask import Flask, render_template
        from jinja2 import DictLoader

        from sc import convert_site
        app = Flask('probe')
        app.jinja_loader = DictLoader({'refcard.html': '{{ run_id }}'})
        mine_done, other_done = threading.Event(), threading.Event()

        def other():
            with app.test_request_context('/'):
                mine_done.wait(10)
                render_template('refcard.html', run_id='other')
                other_done.set()

        def view():
            render_template('refcard.html', run_id='mine')
            mine_done.set()
            other_done.wait(10)
            return 'done'
        thread = threading.Thread(target=other)
        thread.start()
        with app.test_request_context('/'):
            _, card = convert_site._rendered(view)
        thread.join()
        self.assertEqual(card['run_id'], 'mine')


class TemplateTests(unittest.TestCase):
    def test_card_images_are_addressed_like_the_card_page(self):
        # The result page shows the cards with the addresses of the shared card
        # page: fails when EDRefCard changes them, update convert_result.html then.
        shared = (WWW / 'templates' / 'refcard.html').read_text('utf-8')
        for piece in ("run_id + '-' + supported_devices[device]['Template'] + '.jpg'",
                      "run_id + '-' + supported_devices[device]['Template'] + '-' + device_index|string + '.jpg'",
                      "run_id + '-' + base + '.jpg'", "run_id + '-keyboard-layout.jpg'",
                      'image_dir|default(run_id[:2])'):
            self.assertIn(piece, shared)

    def test_convert_pages_keep_their_elite_words(self):
        from sc import convert_site, site
        html = '<title>Convert Elite Dangerous bindings to Star Citizen - SCRefCard</title>'
        self.assertNotEqual(site.rewrite(html), html)   # why these pages skip the rewrite
        self.assertEqual(convert_site.ENDPOINTS, {'sc_convert', 'sc_convert_result'})


if __name__ == '__main__':
    unittest.main()

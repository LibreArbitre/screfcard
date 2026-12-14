"""Star Citizen layouts read into the engine's keys, devices and commands."""
import json
import unittest
from pathlib import Path

import game
from sc import catalogue, devices, inputs
from sc import parser as sc_parser
from scripts.models import Errors

FIXTURES = Path(__file__).resolve().parent.parent / 'fixtures' / 'sc'
VKB = FIXTURES / 'layout_osiris-vkb-2025-10-25_exported.xml'
VIRPIL = FIXTURES / 'layout_VirpilOCT25_exported.xml'
TM = FIXTURES / 'layout_Thrustmaster.T.16000M.and.TWCS.modified.xml'

GROUPS = list(catalogue.ALL_GROUPS)


def parse(xml):
    errors = Errors()
    result = sc_parser.parse('sc-test', xml, GROUPS, errors)
    return result, errors


def layout(joysticks, actions):
    """A minimal layout: joysticks = {instance: product}, actions = [(name, input, mode)]."""
    options = ''.join(f'<options type="joystick" instance="{i}" Product="{p}"/>'
                      for i, p in joysticks.items())
    body = ''.join(f'<action name="{n}"><rebind input="{v}"'
                   + (f' activationMode="{m}"' if m else '') + '/></action>'
                   for n, v, m in actions)
    return (f'<ActionMaps profileName="test">{options}'
            f'<actionmap name="spaceship_movement">{body}</actionmap></ActionMaps>')


def commands(physical, key, modifiers='Unmodified'):
    return list(physical[key]['Binds'][modifiers]['Controls'])


class InputTests(unittest.TestCase):
    def test_split(self):
        self.assertEqual(inputs.split_input('js2_button5'), ('js', 2, ['button5']))
        self.assertEqual(inputs.split_input('kb1_lalt+w'), ('kb', 1, ['lalt', 'w']))
        self.assertEqual(inputs.split_input('kb1_lalt+kb1_w'), ('kb', 1, ['lalt', 'w']))
        self.assertIsNone(inputs.split_input('js1_ '))
        self.assertIsNone(inputs.split_input(''))
        self.assertIsNone(inputs.split_input('nonsense'))

    def test_joystick_names(self):
        self.assertEqual(inputs.joystick_key('button12'), 'Joy_12')
        self.assertEqual(inputs.joystick_key('rotz'), 'Joy_RZAxis')
        self.assertEqual(inputs.joystick_key('slider1'), 'Joy_UAxis')
        self.assertEqual(inputs.joystick_key('hat1_left'), 'Joy_POV1Left')
        self.assertIsNone(inputs.joystick_key('wheel'))

    def test_keyboard_names(self):
        self.assertEqual(inputs.keyboard_key('w'), 'Key_W')
        self.assertEqual(inputs.keyboard_key('lctrl'), 'Key_LeftControl')
        self.assertEqual(inputs.keyboard_key('f11'), 'Key_F11')
        self.assertEqual(inputs.keyboard_key('np_4'), 'Key_Numpad_4')
        self.assertIsNone(inputs.keyboard_key('mouse4'))


class DeviceTests(unittest.TestCase):
    def test_guid_gives_vendor_then_product(self):
        name = ' VKBsim Gladiator EVO R    {0200231D-0000-0000-0000-504944564944}'
        self.assertEqual(devices.device_id(name), '231D0200')
        self.assertEqual(devices.display_name(name), 'VKBsim Gladiator EVO R')

    def test_symbolic_names(self):
        self.assertEqual(devices.device_id('T.16000M {B10A044F-0000-0000-0000-504944564944}'),
                         'T16000M')

    def test_name_without_guid(self):
        self.assertIsNone(devices.device_id('Some stick'))


class LayoutTests(unittest.TestCase):
    def test_vkb_pair(self):
        (physical, _, found), errors = parse(VKB.read_text('utf-8'))
        self.assertEqual(errors.errors, '')
        self.assertEqual(found['231D0200::0']['Template'], 'vkb-gladiator-nxt-premium-right')
        self.assertIn('231D0205::0', found)  # Gladiator EVO L SEM: no template in the repository
        self.assertIn('v_toggle_jump_request', commands(physical, '231D0200::0::Joy_1'))

    def test_t16000m_with_twcs_uses_the_combined_card(self):
        (physical, _, found), _ = parse(TM.read_text('utf-8'))
        self.assertEqual(set(found), {'T16000MFCS::0', 'T16000MTHROTTLE::0'})
        self.assertEqual(found['T16000MFCS::0']['Template'], 't16000mfcs')
        self.assertIn('v_afterburner', commands(physical, 'T16000MTHROTTLE::0::Joy_3'))

    def test_two_identical_sticks_get_their_own_index(self):
        (_, _, found), _ = parse(VIRPIL.read_text('utf-8'))
        self.assertIn('33448390::0', found)
        self.assertIn('33448390::1', found)
        self.assertEqual(found['33444390::0']['Template'], 'vpc-alpha-prime-right')

    def test_photo_card_controllers_and_virtual_joystick(self):
        (_, _, found), _ = parse((FIXTURES / 'layout_19APR2025_exported.xml').read_text('utf-8'))
        self.assertIn('231D012E::0', found)  # STECS Modern Throttle Max (photo card on the site)
        self.assertIn('231D0125::0', found)  # Gunfighter
        self.assertIn('044FB351::0', found)  # F16 MFD 1, drawn on the Cougar MFD template
        (_, _, found), _ = parse((FIXTURES / 'layout_OSAM_BINDINGS_exported.xml').read_text('utf-8'))
        self.assertIn('231D3205::0', found)  # Gladiator NXT EVO Omni Throttle Left + SEM

    def test_keyboard_bindings(self):
        (physical, _, found), _ = parse(VIRPIL.read_text('utf-8'))
        self.assertIn('Keyboard::0', found)
        self.assertIn('v_strafe_back', commands(physical, 'Keyboard::0::Key_LeftControl'))

    def test_empty_input_is_skipped(self):
        xml = layout({1: 'S {0200231D-0000-0000-0000-504944564944}'},
                     [('v_pitch', 'js1_ ', None), ('v_yaw', 'js1_x', None)])
        (physical, _, _), _ = parse(xml)
        self.assertEqual(list(physical), ['231D0200::0::Joy_XAxis'])

    def test_keyboard_combination_is_a_modifier(self):
        xml = layout({}, [('v_toggle_landing_system', 'kb1_lalt+n', None)])
        (physical, modifiers, _), _ = parse(xml)
        key = physical['Keyboard::0::Key_N']
        (modifier_key,) = key['Binds']
        self.assertIn('Key_LeftAlt', modifier_key)
        self.assertIn('Keyboard::0::Key_LeftAlt', modifiers)

    def test_activation_mode_follows_the_label(self):
        xml = layout({1: 'S {0200231D-0000-0000-0000-504944564944}'},
                     [('v_eject', 'js1_button3', 'double_tap'), ('v_brake', 'js1_button4', 'press'),
                      ('v_afterburner', 'js1_button5', 'delayed_hold')])
        (physical, _, _), _ = parse(xml)
        def names(key):
            return [c['Name'] for c in physical[key]['Binds']['Unmodified']['Controls'].values()]
        self.assertTrue(names('231D0200::0::Joy_3')[0].endswith('(double tap)'))
        self.assertNotIn('(', names('231D0200::0::Joy_4')[0])  # press is the usual mode
        self.assertTrue(names('231D0200::0::Joy_5')[0].endswith('(hold)'))

    def test_same_action_in_two_modes(self):
        xml = layout({1: 'S {0200231D-0000-0000-0000-504944564944}'}, [])
        xml = xml.replace('</actionmap>', '<action name="v_eject"><rebind input="js1_button3"/>'
                          '<rebind input="js1_button4" activationMode="double_tap"/></action></actionmap>')
        (physical, _, _), _ = parse(xml)
        self.assertIn('v_eject', commands(physical, '231D0200::0::Joy_3'))
        self.assertIn('v_eject.double_tap', commands(physical, '231D0200::0::Joy_4'))

    def test_unknown_action_keeps_a_readable_label(self):
        xml = layout({1: 'S {0200231D-0000-0000-0000-504944564944}'},
                     [('v_brand_new_action', 'js1_button2', None)])
        (physical, _, _), _ = parse(xml)
        control = physical['231D0200::0::Joy_2']['Binds']['Unmodified']['Controls']['v_brand_new_action']
        self.assertEqual(control['Group'], 'Misc')
        self.assertEqual(control['Name'], 'Brand new action')

    def test_unknown_actions_are_listed(self):
        xml = layout({1: 'S {0200231D-0000-0000-0000-504944564944}'},
                     [('v_brand_new_action', 'js1_button2', 'double_tap'), ('v_pitch', 'js1_y', None)])
        self.assertEqual(sc_parser.unknown_actions(sc_parser.to_binds(xml)), ['v_brand_new_action'])

    def test_unknown_action_report(self):
        import tempfile
        from sc import unknown_actions
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'ab'
            folder.mkdir()
            xml = layout({1: 'S {0200231D-0000-0000-0000-504944564944}'},
                         [('v_brand_new_action', 'js1_button2', None)])
            (folder / 'ab-one.binds').write_text(xml, 'utf-8')
            (folder / 'ab-two.binds').write_text(xml, 'utf-8')
            (folder / 'ab-elite.binds').write_text('<Root PresetName="x"/>', 'utf-8')
            counts, layouts = unknown_actions.scan(tmp)
        self.assertEqual(layouts, 2)
        self.assertEqual(counts['v_brand_new_action'], 2)

    def test_unreadable_file(self):
        (physical, _, found), errors = parse('this is not xml')
        self.assertEqual((physical, found), ({}, {}))
        self.assertIn('Star Citizen layout', errors.errors)

    def test_profile_name(self):
        self.assertEqual(sc_parser.profile_name(VKB.read_text('utf-8')), 'osiris-vkb-2025-10-25')
        self.assertIsNone(sc_parser.profile_name('<ActionMaps/>'))


class CatalogueTests(unittest.TestCase):
    def test_every_game_actionmap_has_a_group(self):
        data = json.loads(catalogue.DATA.read_text('utf-8'))['actions']
        maps = {info['map'] for info in data.values()}
        ignored = {'RemoteRigidEntityController', 'server_renderer'}
        self.assertEqual(sorted(maps - set(catalogue.GROUP_OF_MAP) - ignored), [])

    def test_actions_missing_from_the_game_list_have_a_group(self):
        extra = json.loads(catalogue.EXTRA.read_text('utf-8'))['actions']
        self.assertTrue(extra)
        for name, info in extra.items():
            self.assertIn(info['map'], catalogue.GROUP_OF_MAP, name)
            self.assertNotEqual(catalogue.catalogue()[name]['Group'], 'Misc', name)
        self.assertEqual(catalogue.catalogue()['v_toggle_vtol']['Group'], 'Flight')
        self.assertEqual(catalogue.catalogue()['v_light_amplification_on']['Name'], 'Light amplification on')

    def test_entries_have_the_engine_fields(self):
        entry = catalogue.catalogue()['v_pitch']
        self.assertEqual(entry['Group'], 'Flight')
        self.assertEqual(entry['Type'], 'Analogue')
        for field in ('Category', 'Order', 'Name', 'HideIfSameAs'):
            self.assertIn(field, entry)


class GameProfileTests(unittest.TestCase):
    def test_star_citizen_profile(self):
        sc = game.profile_for('sc')
        self.assertTrue(sc.accepts('layout_mine_exported.xml'))
        self.assertFalse(sc.accepts('Custom.4.2.binds'))
        self.assertEqual(sc.title(VKB.read_text('utf-8')), 'osiris-vkb-2025-10-25')
        self.assertEqual(sc.every_group(), GROUPS)
        self.assertFalse(sc.has('card_search'))

    def test_group_choice_from_the_form(self):
        from werkzeug.datastructures import MultiDict
        sc = game.profile_for('sc')
        self.assertEqual(sc.display_groups(MultiDict([('scgroup', 'Weapons'), ('scgroup', 'Flight'),
                                                      ('scgroup', 'Nonsense')])), ['Flight', 'Weapons'])
        self.assertEqual(sc.display_groups(MultiDict()), GROUPS)  # no field: every group

    def test_elite_title_rules_unchanged(self):
        self.assertEqual(game.ED.title('<Root PresetName="My HOTAS">'), 'My HOTAS')
        self.assertIsNone(game.ED.title('<Root PresetName="Custom">'))
        self.assertIsNone(game.ED.title('<Root>'))


if __name__ == '__main__':
    unittest.main()


class EliteNamesTests(unittest.TestCase):
    def test_sticks_known_to_elite_by_name(self):
        from sc import devices
        warthog = 'Joystick - HOTAS Warthog {0402044F-0000-0000-0000-504944564944}'
        self.assertEqual(devices.device_id(warthog), 'ThrustMasterWarthogJoystick')
        pedals = 'Saitek Pro Flight Combat Rudder Pedals {076406A3-0000-0000-0000-504944564944}'
        self.assertEqual(devices.device_id(pedals), 'SaitekProFlightCombatRudderPedals')
        # checked names win, a stick a card knows by its ids keeps them
        self.assertEqual(devices.device_id('T.16000M {B10A044F-0000-0000-0000-504944564944}'), 'T16000M')
        self.assertEqual(devices.device_id('VKBsim Gladiator EVO R {0200231D-0000-0000-0000-504944564944}'),
                         '231D0200')

    def test_every_name_is_one_a_card_handles(self):
        from sc import devices
        from scripts.bindingsData import supportedDevices
        handled = {k.split('::')[0] for d in supportedDevices.values() for k in d['HandledDevices']}
        self.assertGreater(len(devices.elite_names()), 20)
        for vid_pid, name in devices.elite_names().items():
            self.assertIn(name, handled)
            self.assertNotIn(vid_pid, handled)


"""Elite Dangerous bindings (.binds) rewritten as a Star Citizen layout file.

The reverse of parser.py: that module reads a layout into the engine's
vocabulary (Elite Dangerous device ids and key names), this one writes a
layout from a bindings file that is already in that vocabulary. The layout
it writes, read back by parser.to_binds, gives the same devices and keys.

    data/ed_to_sc.json   command -> action, in data
    convert(text)        -> Conversion(xml, report)

What carries over: the same buttons, hats, axes and keys, on the same
controllers; Shift, Ctrl and Alt held with a key; the inversion of the flight
axes. What does not: a held button used as a modifier, half an axis used as a
button, curves and dead zones, and every command Star Citizen has no
equivalent for. Nothing is guessed: what is not converted is listed in the
report with its reason.

Star Citizen keeps one keyboard-or-mouse binding and one joystick binding
per action (no real layout holds two joystick inputs for one action), where
Elite Dangerous has a primary and a secondary of any kind.
"""
import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from lxml import etree

from . import catalogue, devices, inputs

DATA = Path(__file__).resolve().parent / 'data' / 'ed_to_sc.json'

# Why a bound command, or one of its bindings, is not in the layout
NO_EQUIVALENT = 'no_equivalent'   # nothing like it in Star Citizen
CONTEXT = 'context'               # landing and alternate controls
MODIFIER = 'modifier'             # held button other than Shift/Ctrl/Alt with a key
SLOT_TAKEN = 'slot_taken'         # second binding of the same kind for one action
SAME_ACTION = 'same_action'       # another command already has the action
HALF_AXIS = 'half_axis'           # Pos_/Neg_ axis used as a button
MOUSE_AXIS = 'mouse_axis'
GAMEPAD = 'gamepad'
UNKNOWN_KEY = 'unknown_key'

FORWARD_ONLY = 'Bindings_ThrottleForewardOnly'  # Elite's own spelling
KEYBOARD_PRODUCT = 'Keyboard  {6F1D2B61-D5A0-11CF-BFC7-444553540000}'
GUID_TAIL = '0000-0000-0000-504944564944'       # "PIDVID" in ASCII

# Header categories of the layout, by action map (as the game writes them)
CATEGORIES = (('@ui_CCSpaceFlight', lambda m: m.startswith('spaceship_')),
              ('@ui_CCSeatGeneral', lambda m: m == 'seat_general'),
              ('@ui_CGLightControllerDesc', lambda m: m == 'lights_controller'))

_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
_SLOTS = ('Binding', 'Primary', 'Secondary')
_NO_DEVICE = ('', '{NoDevice}')
_VID_PID = re.compile(r'[0-9A-Fa-f]{8}')


class NotBindings(ValueError):
    """The text is not an Elite Dangerous bindings file."""


@cache
def table():
    return json.loads(DATA.read_text('utf-8'))


def is_context_override(command):
    overrides = table()['context_overrides']
    return command.endswith(tuple(overrides['suffixes'])) or command in overrides['commands']


# ---- inputs: engine key names -> Star Citizen input names ----

_SC_AXES = {key: name for name, key in inputs.JOY_AXES.items()}
_SC_HATS = {word: name for name, word in inputs.HAT_DIRECTIONS.items()}
_SC_KEYS = {key: name for name, key in inputs.KEYS.items()}
_MODIFIERS = {inputs.KEYS[name]: name for name in inputs.MODIFIER_KEYS}
_MOUSE = {'Mouse_1': 'mouse1', 'Mouse_2': 'mouse2', 'Mouse_3': 'mouse3', 'Mouse_4': 'mouse4',
          'Mouse_5': 'mouse5', 'Pos_Mouse_ZAxis': 'mwheel_up', 'Neg_Mouse_ZAxis': 'mwheel_down'}


def joystick_input(key):
    """'button5' for Joy_5, 'rotz' for Joy_RZAxis, 'hat1_up' for Joy_POV1Up; None when unknown."""
    if key in _SC_AXES:
        return _SC_AXES[key]
    match = re.fullmatch(r'Joy_(\d+)', key)
    if match:
        return f'button{int(match.group(1))}'
    match = re.fullmatch(r'Joy_POV(\d+)(Up|Down|Left|Right)', key)
    if match:
        return f'hat{int(match.group(1))}_{_SC_HATS[match.group(2)]}'
    return None


def _named_key(key):
    """Star Citizen name of a key that has the same name on every keyboard layout
    (or of any key of a US keyboard)."""
    if key in _SC_KEYS:
        return _SC_KEYS[key]
    match = re.fullmatch(r'Key_([A-Z0-9])', key)
    if match:
        return match.group(1).lower()
    match = re.fullmatch(r'Key_F(\d{1,2})', key)
    if match:
        return f'f{int(match.group(1))}'
    match = re.fullmatch(r'Key_Numpad_(\d)', key)
    if match:
        return f'np_{match.group(1)}'
    return None


# Elite Dangerous names a key after the character it types on the player's
# layout (Key_Z for the key above S on a French keyboard); Star Citizen names
# it after its place on the keyboard, in US words (w). The engine's keyboard
# drawings give the place of each name, layout by layout.
KEYBOARD_LAYOUTS = {'fr-FR': 'ISO 105 AZERTY', 'de-DE': 'ISO 105 QWERTZ', 'de-AT': 'ISO 105 QWERTZ',
                    'en-GB': 'ISO 105'}
_REFERENCE = 'ISO 105'
# Keys of the reference drawing (a British keyboard) whose place is not the
# place of the US key of that name: the key left of Enter is the US backslash
# key, and the key right of the left Shift has no US name.
_REFERENCE_PLACES = {'Key_Hash': 'backslash', 'Key_BackSlash': None}
SAME_AS_US = ('', 'en-US')


def _places(layout_name):
    """[(row, column, engine key)] of a keyboard drawing."""
    from scripts.keyboardLayouts import keyboardLayouts
    found = []
    for r, row in enumerate(keyboardLayouts[layout_name]):
        column = 0
        for item in row:
            if isinstance(item, dict):
                continue
            found.append((r, column, item[1] if isinstance(item, list) else f'Key_{item}'))
            column += 1
    return found


@cache
def _layout_keys(layout_name):
    """{engine key on that layout: Star Citizen name or None}, by place on the keyboard."""
    reference = {(r, c): key for r, c, key in _places(_REFERENCE)}
    keys = {}
    for r, c, key in _places(layout_name):
        us = reference.get((r, c))
        if us is None:
            continue
        keys[key] = _REFERENCE_PLACES[us] if us in _REFERENCE_PLACES else _named_key(us)
    return keys


def keyboard_input(key, layout=''):
    """Star Citizen name of a key of an Elite Dangerous file written on that
    keyboard layout (its <KeyboardLayout>); None when it has no known name."""
    drawing = KEYBOARD_LAYOUTS.get(layout)
    if drawing:
        keys = _layout_keys(drawing)
        if key in keys:
            return keys[key]
    return _named_key(key)


# ---- devices ----

@cache
def _symbolic_ids():
    """{Elite's device name: vendor+product}, from Elite's own table and the
    names checked on real layouts (devices.SYMBOLIC_NAMES)."""
    ids = {name: vid_pid for vid_pid, name in devices.SYMBOLIC_NAMES.items()}
    try:
        text = devices.DEVICE_MAPPINGS.read_text('utf-8', errors='replace')
    except OSError:
        return ids
    for match in re.finditer(r'<(\w+)>\s*<PID>([0-9A-Fa-f]{4})</PID>\s*<VID>([0-9A-Fa-f]{4})</VID>', text):
        if match.group(1) != 'Alternative':
            ids.setdefault(match.group(1), (match.group(3) + match.group(2)).upper())
    return ids


def vendor_product(device):
    """'334444B0' for a device of a bindings file (already an id, or a name
    Elite Dangerous gives it); None when its ids are not known."""
    if _VID_PID.fullmatch(device):
        return device.upper()
    return _symbolic_ids().get(device)


def product_name(name, vid_pid):
    """The Product a layout gives a joystick: its name then its DirectInput
    product GUID (product id, then vendor id)."""
    if not vid_pid:
        return name
    return f'{name} {{{vid_pid[4:]}{vid_pid[:4]}-{GUID_TAIL}}}'


def engine_name(device):
    """Name of a controller the engine has a built-in card for, None otherwise."""
    from scripts.bindingsData import supportedDevices
    from scripts.device_names import legacy_name
    for key, entry in supportedDevices.items():
        if device in {handled.split('::')[0] for handled in entry['HandledDevices']}:
            return legacy_name(key)
    return None


# ---- reading the bindings file ----

@dataclass(frozen=True)
class _Bound:
    """One binding of a command, as the bindings file has it."""
    device: str
    index: int
    key: str
    modifiers: tuple   # ((device, key), ...)


def _bindings(element):
    found = []
    for slot in _SLOTS:
        binding = element.find(slot)
        if binding is None:
            continue
        device, key = binding.get('Device') or '', binding.get('Key') or ''
        if device in _NO_DEVICE or not key:
            continue
        modifiers = tuple((m.get('Device') or '', m.get('Key') or '') for m in binding.findall('Modifier'))
        found.append(_Bound(device, int(binding.get('DeviceIndex') or 0), key, modifiers))
    return found


def _value(element, child):
    node = element.find(child) if element is not None else None
    return node.get('Value') if node is not None else None


def _label(bound):
    """'Button 5', 'Hat 1 up', 'LeftControl + Space': a binding in plain words."""
    def one(key):
        match = re.fullmatch(r'Joy_(\d+)', key)
        if match:
            return f'Button {match.group(1)}'
        match = re.fullmatch(r'Joy_POV(\d+)(\w+)', key)
        if match:
            return f'Hat {match.group(1)} {match.group(2).lower()}'
        match = re.fullmatch(r'(Pos_|Neg_)?Joy_(\w+)Axis', key)
        if match:
            half = {'Pos_': ' (positive half)', 'Neg_': ' (negative half)'}.get(match.group(1), '')
            return f'{match.group(2)} axis{half}'
        return key.removeprefix('Key_').replace('_', ' ')
    return ' + '.join([one(key) for _, key in bound.modifiers] + [one(bound.key)])


class _Skip(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _translate(bound, layout):
    """('js', (device, index), 'button5') or ('kb', None, 'lctrl+space') of a
    binding; raises _Skip with the reason when it cannot be written."""
    key = bound.key
    if key.startswith(('Pos_Joy_', 'Neg_Joy_')):
        raise _Skip(HALF_AXIS)
    if key.startswith('Joy_'):
        name = joystick_input(key)
        if name is None:
            raise _Skip(UNKNOWN_KEY)
        if bound.modifiers:
            raise _Skip(MODIFIER)
        return 'js', (bound.device, bound.index), name
    if key.startswith('Key_'):
        name = keyboard_input(key, layout)
        if name is None:
            raise _Skip(UNKNOWN_KEY)
        held = []
        for device, modifier in bound.modifiers:
            if device != 'Keyboard' or modifier not in _MODIFIERS:
                raise _Skip(MODIFIER)
            held.append(_MODIFIERS[modifier])
        return 'kb', None, '+'.join(held + [name])
    if key in _MOUSE:
        if bound.modifiers:
            raise _Skip(MODIFIER)
        return 'mo', None, _MOUSE[key]
    if 'Mouse_' in key:
        raise _Skip(MOUSE_AXIS)
    if key.startswith(('Pad_', 'GamePad_')):
        raise _Skip(GAMEPAD)
    raise _Skip(UNKNOWN_KEY)


# ---- conversion ----

@dataclass
class Conversion:
    xml: str        # the layout file
    report: dict    # what was converted and what was not (JSON-serialisable)


def clean_profile_name(name, default='Elite_Dangerous'):
    """A profile name the game's file names and menus take: letters, digits, _ and -."""
    name = re.sub(r'[^A-Za-z0-9_-]+', '_', name or '').strip('_-')[:40]
    return name or default


def _root(text):
    try:
        root = etree.fromstring(text.encode('utf-8') if isinstance(text, str) else text, parser=_PARSER)
    except (etree.XMLSyntaxError, ValueError) as e:
        raise NotBindings(str(e)) from None
    if root.tag != 'Root' or not any(child.find(slot) is not None for child in root for slot in _SLOTS):
        raise NotBindings('not an Elite Dangerous bindings file')
    return root


def convert(text, profile_name=None, namer=None, keyboard=True, keypads=(), last=()):
    """Conversion of an Elite Dangerous bindings file.

    profile_name: name of the Star Citizen profile (cleaned); by default
        'Elite_' + the PresetName of the file.
    namer: callable(device id) -> controller name or None, for the names
        written in the layout and the report (engine_name by default).
    keyboard: False leaves the keyboard and mouse bindings out (Star Citizen
        binds nearly every key by default; a player may only want the sticks).
    keypads: ids of the keypads that type keyboard keys and have no joystick
        input of their own (Razer Tartarus V2). Elite Dangerous writes its
        default joystick bindings for them; converted, they would take js1 and
        the actions of the real stick. They are left out, and named in the report.
    last: ids of the controllers converted after all the others (Razer Tartarus
        Pro: its analog keys can be a joystick, but seldom the main one).
    """
    root = _root(text)
    commands = table()['commands']
    known = catalogue.catalogue()
    from scripts.controlsData import controls
    namer = namer or engine_name

    preset = root.get('PresetName') or ''
    layout = (root.findtext('KeyboardLayout') or '').strip()
    forward_only = _value(root, 'ThrottleRange') == FORWARD_ONLY
    left_out = 0
    keypads = {str(device).upper() for device in keypads}
    last = {str(device).upper() for device in last}
    ignored = {}   # keypad id -> bindings left out

    def bindings(element):
        nonlocal left_out
        found = []
        for bound in _bindings(element):
            if bound.device.upper() in keypads:
                ignored[bound.device] = ignored.get(bound.device, 0) + 1
            else:
                found.append(bound)
        if not keyboard:
            kept = [b for b in found if b.device not in ('Keyboard', 'Mouse')]
            left_out += len(found) - len(kept)
            return kept
        return found

    # an old preset can list a command twice: every element is read
    elements = [(child.tag, child) for child in root if isinstance(child.tag, str) and _bindings(child)]

    def device_name(device):
        return namer(device) or (device if not _VID_PID.fullmatch(device) else f'Joystick {device.upper()}')

    def describe(command, bound):
        entry = controls.get(command, {})
        device = bound.device
        return {'command': command, 'label': entry.get('Name') or command,
                'group': entry.get('Group') or 'Misc',
                'device': device if device in ('Keyboard', 'Mouse') else device_name(device),
                'input': _label(bound)}

    converted, todo, none = [], [], []
    taken = {}        # (action, 'js' or 'kb') -> command
    stick_order = []  # (device, index), in the order the conversion meets them

    # commands with an equivalent, in the order of the table
    # A keypad with a joystick of its own comes after the real sticks: it takes
    # neither js1 nor an action from them.
    bound_to = {}
    for tag, element in elements:
        if tag in commands:
            bound_to.setdefault(tag, []).extend((element, b) for b in bindings(element))
    for final in (False, True):
        for command, rule in commands.items():
            if forward_only and 'forward_only' in rule:
                rule = {**rule, **rule['forward_only']}
            action = rule['action']
            info = known[action]
            for element, bound in bound_to.get(command, ()):
                if (bound.device.upper() in last) != final:
                    continue
                entry = {**describe(command, bound), 'action': action, 'action_label': info['Name'],
                         'action_group': info['Group']}
                try:
                    kind, stick, name = _translate(bound, layout)
                    slot = 'js' if kind == 'js' else 'kb'
                    holder = taken.get((action, slot))
                    if holder is not None:
                        raise _Skip(SLOT_TAKEN if holder == command else SAME_ACTION)
                except _Skip as skip:
                    entry['reason'] = skip.reason
                    if skip.reason == SAME_ACTION:
                        entry['other'] = controls.get(taken[(action, slot)], {}).get('Name') or taken[(action, slot)]
                    todo.append(entry)
                    continue
                taken[(action, slot)] = command
                if stick is not None and stick not in stick_order:
                    stick_order.append(stick)
                inverted = None
                if rule.get('option') and kind == 'js' and inputs.is_axis(bound.key):
                    flag = _value(element, 'Inverted') == '1'
                    inverted = flag if rule.get('sense', 'same') == 'same' else not flag
                entry.update(kind=kind, stick=stick, name=name, option=rule.get('option'), inverted=inverted,
                             note=rule.get('note'),
                             source=[bound.device, bound.index, bound.key, [key for _, key in bound.modifiers]])
                converted.append(entry)

    # every other bound command
    for command, element in elements:
        if command in commands:
            continue
        reason = CONTEXT if is_context_override(command) else NO_EQUIVALENT
        for bound in bindings(element):
            none.append({**describe(command, bound), 'reason': reason})

    # joysticks: js1, js2... in the order met; two of the same model keep Elite's order
    sticks = sorted(stick_order, key=lambda s: (min(stick_order.index(o) for o in stick_order
                                                    if o[0] == s[0]), s[1]))
    instance = {stick: number for number, stick in enumerate(sticks, start=1)}
    joysticks = []
    for stick, number in instance.items():
        vid_pid = vendor_product(stick[0])
        name = device_name(stick[0])
        joysticks.append({'instance': number, 'device': stick[0], 'index': stick[1], 'name': name,
                          'vid_pid': vid_pid, 'product': product_name(name, vid_pid),
                          'binds': sum(1 for e in converted if e['stick'] == stick), 'invert': []})

    for entry in converted:
        stick = entry.pop('stick')
        kind, name = entry.pop('kind'), entry.pop('name')
        if kind == 'js':
            entry['sc_input'] = f'js{instance[stick]}_{name}'
            entry['device'] = f"{entry['device']} (js{instance[stick]})"
            if entry['inverted']:
                options = joysticks[instance[stick] - 1]['invert']
                if entry['option'] not in options:
                    options.append(entry['option'])
        else:
            entry['sc_input'] = f"{'mo' if kind == 'mo' else 'kb'}1_{name}"

    profile = clean_profile_name(profile_name, default=clean_profile_name(f'Elite_{preset}'))
    xml = _write(profile, joysticks, converted)

    shared = {}
    for entry in converted:
        shared.setdefault(entry['sc_input'], []).append(entry['action_label'])
    report = {
        'preset': preset,
        'profile': profile,
        'keyboard_layout': layout,
        'keyboard_by_place': layout in KEYBOARD_LAYOUTS,
        'keyboard_known': layout in KEYBOARD_LAYOUTS or layout in SAME_AS_US,
        'forward_only': forward_only,
        'joysticks': joysticks,
        'converted': converted,
        'todo': todo,
        'none': none,
        'shared': {key: labels for key, labels in shared.items() if len(labels) > 1},
        'has_axes': any(e['inverted'] is not None for e in converted),
        'has_keys': any(e['sc_input'].startswith('kb1_') for e in converted),
        'has_sliders': any(re.search(r'_slider\d$', e['sc_input']) for e in converted),
        'keyboard_left_out': left_out,
        'keypads_left_out': [{'name': device_name(device), 'binds': count}
                             for device, count in sorted(ignored.items())],
    }
    return Conversion(xml, report)


def _write(profile, joysticks, converted):
    """The layout file, laid out as the game exports it."""
    actions = catalogue._actions()
    root = etree.Element('ActionMaps', version='1', optionsVersion='2', rebindVersion='2',
                         profileName=profile)
    header = etree.SubElement(root, 'CustomisationUIHeader', label=profile, description='', image='')
    listed = etree.SubElement(header, 'devices')
    etree.SubElement(listed, 'keyboard', instance='1')
    etree.SubElement(listed, 'mouse', instance='1')
    for stick in joysticks:
        etree.SubElement(listed, 'joystick', instance=str(stick['instance']))
    maps = list(dict.fromkeys(actions[e['action']]['map'] for e in converted))
    categories = etree.SubElement(header, 'categories')
    for label, applies in CATEGORIES:
        if any(applies(m) for m in maps):
            etree.SubElement(categories, 'category', label=label)

    etree.SubElement(root, 'options', type='keyboard', instance='1', Product=KEYBOARD_PRODUCT)
    for stick in joysticks:
        options = etree.SubElement(root, 'options', type='joystick', instance=str(stick['instance']),
                                   Product=stick['product'])
        for option in stick['invert']:
            etree.SubElement(options, option, invert='1')
    etree.SubElement(root, 'modifiers')

    by_map = {}
    for entry in converted:
        by_map.setdefault(actions[entry['action']]['map'], {}).setdefault(entry['action'], []).append(entry)
    order = list(dict.fromkeys(info['map'] for info in actions.values()))
    for map_name in sorted(by_map, key=order.index):
        actionmap = etree.SubElement(root, 'actionmap', name=map_name)
        for action in sorted(by_map[map_name], key=lambda a: actions[a].get('order', 9999)):
            element = etree.SubElement(actionmap, 'action', name=action)
            for entry in by_map[map_name][action]:
                etree.SubElement(element, 'rebind', input=entry['sc_input'])
    etree.indent(root, space=' ')
    return etree.tostring(root, encoding='unicode') + '\n'

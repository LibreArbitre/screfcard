"""Read a Star Citizen layout file (layout_<name>_exported.xml).

The layout is rewritten as an Elite Dangerous bindings document (one element
per action, one <Binding> per input, Elite Dangerous device ids and key
names), then read by the shared parser with the Star Citizen catalogue. The
shared parser's device rules (T.16000M with its TWCS throttle, VKB virtual
controllers, VIRPIL 32-button mode) therefore apply to Star Citizen as well.

What a layout holds:
  <options type="joystick" instance="N" Product="name {PIDVID-...}"/>
      which controller is jsN
  <actionmap name="..."><action name="..."><rebind input="js1_button5"/>
      the player's bindings; only actions the player changed are listed,
      and an empty input ("js1_ ") clears a default binding
"""
import json

from lxml import etree

from scripts.parser import parseBindings

from . import catalogue, devices, inputs

# Separates an action from its activation mode in the element names of the
# rewritten document: v_eject.double_tap (catalogue.Catalogue.get reads it)
MODE_SEPARATOR = '.'

_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


def _root(xml):
    data = xml.encode('utf-8') if isinstance(xml, str) else xml
    return etree.fromstring(data, parser=_PARSER)


def is_layout(xml):
    """True when the text is a Star Citizen layout file."""
    try:
        return _root(xml).tag == 'ActionMaps'
    except (etree.XMLSyntaxError, ValueError):
        return False


def profile_name(xml):
    """The profile name the player gave on export, None when absent."""
    try:
        name = (_root(xml).get('profileName') or '').strip()
    except (etree.XMLSyntaxError, ValueError):
        return None
    return name or None


MOUSE, GAMEPAD = 'SCMouse', 'SCGamepad'


def joysticks(root):
    """{instance: (engine device id, device index, product name)} for each joystick."""
    found = {}
    seen = {}
    options = sorted(root.iter('options'), key=lambda o: int(o.get('instance') or 0))
    for option in options:
        if option.get('type') != 'joystick':
            continue
        instance = int(option.get('instance') or 0)
        product = option.get('Product', '')
        device = devices.device_id(product) or f'SCJoystick{instance}'
        index = seen.get(device, 0)
        seen[device] = index + 1
        found[instance] = (device, index, devices.display_name(product))
    return found


def device_names(xml):
    """{'device::index': 'vJoy Device (js1)'} for each joystick of the profile."""
    root = _root(xml)
    names = {}
    for instance, (device, index, name) in joysticks(root).items():
        names[f'{device}::{index}'] = f'{name or device} (js{instance})'
    names[f'{MOUSE}::0'] = 'Mouse'
    for option in root.iter('options'):
        if option.get('type') == 'gamepad':
            instance = int(option.get('instance') or 1)
            names[f'{GAMEPAD}::{max(instance - 1, 0)}'] = (option.get('Product') or 'Gamepad').strip()
    return names


def hardware_ids(xml):
    """Ids of the joysticks a layout names, as the photo cards and the aliases
    know them: vendor and product, and the name the engine gives that stick."""
    try:
        sticks = joysticks(_root(xml)).values()
        products = [option.get('Product') for option in _root(xml).iter('options')]
    except (etree.XMLSyntaxError, ValueError):
        return set()
    return ({device for device, _, _ in sticks} | {devices.vendor_product(p) for p in products}) - {None}


def _binding(device, index, key, modifiers):
    element = etree.Element('Binding', Device=device, DeviceIndex=str(index), Key=key)
    for mod_device, mod_index, mod_key in modifiers:
        etree.SubElement(element, 'Modifier', Device=mod_device, DeviceIndex=str(mod_index),
                         Key=mod_key)
    return element


def _translate(parts, kind, instance, sticks):
    """(device, index, key, modifiers) of one input, None when it cannot be drawn."""
    if kind == 'js':
        device, index, _ = sticks.get(instance, (f'SCJoystick{instance}', 0, ''))
        keys = [inputs.joystick_key(p) for p in parts]
        if None in keys:
            return None
        modifiers = [(device, index, k) for k in keys[:-1]]
        return device, index, keys[-1], modifiers
    if kind == 'kb':
        keys = [inputs.keyboard_key(p) for p in parts]
        if None in keys:
            return None
        modifiers = [('Keyboard', 0, k) for k in keys[:-1]]
        return 'Keyboard', 0, keys[-1], modifiers
    if kind in ('mo', 'gp'):
        # no picture of them: a list card each (game.SC.list_only)
        device = MOUSE if kind == 'mo' else GAMEPAD
        make = inputs.mouse_key if kind == 'mo' else inputs.pad_key
        keys = [make(p) for p in parts]
        index = max(instance - 1, 0)
        return device, index, keys[-1], [(device, index, k) for k in keys[:-1]]
    return None


def to_binds(xml):
    """The layout as an Elite Dangerous bindings document (lxml element)."""
    root = _root(xml)
    sticks = joysticks(root)
    out = etree.Element('Root', PresetName=root.get('profileName') or 'Star Citizen')
    for actionmap in root.iter('actionmap'):
        for action in actionmap.iter('action'):
            name = action.get('name')
            if not name:
                continue
            bindings = {}  # element name -> bindings, one element per activation mode
            for rebind in action.iter('rebind'):
                split = inputs.split_input(rebind.get('input'))
                if split is None:
                    continue
                kind, instance, parts = split
                translated = _translate(parts, kind, instance, sticks)
                if translated is None:
                    continue
                device, index, key, modifiers = translated
                mode = rebind.get('activationMode') or action.get('activationMode') or ''
                tag = f'{name}{MODE_SEPARATOR}{mode}' if mode in catalogue.MODE_LABELS else name
                bindings.setdefault(tag, []).append(_binding(device, index, key, modifiers))
            for tag, elements in bindings.items():
                etree.SubElement(out, tag).extend(elements)
    return out


def _keypad_cards():
    """{hardware id: keys it types} of the published cards filled from the
    keyboard (reads_keyboard, Razer Tartarus)."""
    from scripts import database
    from scripts.utils import logError
    if not database.DB_PATH:
        return {}
    cards = {}
    try:
        for row in database.get_published_controller_mappings():
            mapping = json.loads(row.get('mapping_json') or '{}')
            if not mapping.get('reads_keyboard'):
                continue
            keys = {str(line.get('joy')) for box in mapping.get('boxes') or [] for line in box.get('rows') or []
                    if str(line.get('joy') or '').startswith('Key_')}
            for device in mapping.get('device_ids') or [row.get('device_id')]:
                cards[str(device).upper()] = keys
    except Exception as e:  # the other cards are still worth drawing
        logError(f'cannot load the keypad cards: {e}\n')
    return cards


def add_named_keypads(xml, physical_keys, devices_found):
    """A keypad that types keyboard keys gets its card as soon as the layout names
    it: it seldom has a joystick binding of its own. Only when one of the keys it
    types is bound, or its card would be empty."""
    typed = {key['Key'] for key in physical_keys.values() if key.get('Device') == 'Keyboard'}
    named = [f'{device}::{index}' for device, index, _ in joysticks(_root(xml)).values()]
    missing = [key for key in named if key not in devices_found]
    if not typed or not missing:
        return
    cards = _keypad_cards()
    for key in missing:
        if cards.get(key.split('::')[0].upper(), set()) & typed:
            devices_found[key] = None


def parse(run_id, xml, display_groups, errors):
    """Same result as scripts.parser.parseBindings, from a Star Citizen layout."""
    try:
        document = to_binds(xml)
    except (etree.XMLSyntaxError, ValueError) as e:
        errors.errors = ('<h3>There was a problem reading the file you supplied.</h3>'
                         '<p>It does not look like a Star Citizen layout file '
                         '(layout_&lt;name&gt;_exported.xml).</p>')
        from scripts.utils import logError
        logError(f'{run_id}: unreadable Star Citizen layout: {e}\n')
        return {}, {}, {}
    unknown = unknown_actions(document)
    if unknown:
        from scripts.utils import logError
        logError(f'{run_id}: Star Citizen actions not in the catalogue: {", ".join(unknown)}\n')
    text = etree.tostring(document, encoding='unicode')
    physical_keys, modifiers, found = parseBindings(run_id, text, display_groups, errors,
                                                    catalogue=catalogue.catalogue())
    add_named_keypads(xml, physical_keys, found)
    return physical_keys, modifiers, found


def unknown_actions(document):
    """Bound actions of a rewritten document that the catalogue does not list
    (added or renamed by a patch since the catalogue was built)."""
    known = catalogue.catalogue()
    names = {element.tag.partition(MODE_SEPARATOR)[0] for element in document}
    return sorted(name for name in names if name not in known)

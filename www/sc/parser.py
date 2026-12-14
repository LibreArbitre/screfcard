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
from lxml import etree

from scripts.parser import parseBindings

from . import catalogue, devices, inputs

# Activation modes drawn like Elite Dangerous "hold" bindings
HOLD_MODES = frozenset({'hold', 'delayed_hold', 'delayed_hold_long', 'delayed_hold_no_retrigger',
                        'hold_no_retrigger', 'hold_toggle'})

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


def _binding(device, index, key, modifiers, hold):
    element = etree.Element('Binding', Device=device, DeviceIndex=str(index), Key=key)
    for mod_device, mod_index, mod_key in modifiers:
        etree.SubElement(element, 'Modifier', Device=mod_device, DeviceIndex=str(mod_index),
                         Key=mod_key)
    if hold:
        etree.SubElement(element, 'Hold')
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
    # Mouse and gamepad: not drawn yet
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
            bindings = []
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
                bindings.append(_binding(device, index, key, modifiers, mode in HOLD_MODES))
            if bindings:
                element = etree.SubElement(out, name)
                element.extend(bindings)
    return out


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
    text = etree.tostring(document, encoding='unicode')
    return parseBindings(run_id, text, display_groups, errors, catalogue=catalogue.catalogue())

"""Star Citizen joystick names, written as the engine's device ids.

A layout file names each joystick by its DirectInput product name, which
ends with the product GUID: " VKBsim Gladiator EVO R {0200231D-0000-0000-
0000-504944564944}". Its first eight digits are the product id then the
vendor id. Elite Dangerous names the same stick by vendor then product,
231D0200, which is the id the engine knows it by.

Some older controllers are known to the engine only by the symbolic name
Elite Dangerous gives them (T16000M, SaitekX52...), as Elite writes them in a
bindings file. Elite's own table, bindings/Defaults 3.3/DeviceMappings.xml,
gives each of these names with its vendor and product ids: a stick with those
ids gets the name, so the engine finds its card. SYMBOLIC_NAMES adds the ids
checked against real layout files.
"""
import re
from functools import cache
from pathlib import Path

DEVICE_MAPPINGS = Path(__file__).resolve().parents[2] / 'bindings' / 'Defaults 3.3' / 'DeviceMappings.xml'

# Vendor+product -> name Elite Dangerous uses for the device, checked against
# real layout files (they win over DeviceMappings.xml).
SYMBOLIC_NAMES = {
    '044FB10A': 'T16000M',          # Thrustmaster T.16000M
    '044FB687': 'T16000MTHROTTLE',  # Thrustmaster TWCS Throttle
}

# The longest name met in real layouts has 57 characters
NAME_LENGTH = 80

_GUID = re.compile(r'\{([0-9A-Fa-f]{4})([0-9A-Fa-f]{4})-0000-0000-0000-504944564944\}')


def vendor_product(product_name):
    """'231D0200' from a product name ending with its DirectInput GUID, None otherwise."""
    match = _GUID.search(product_name or '')
    if not match:
        return None
    product, vendor = match.group(1), match.group(2)
    return f'{vendor}{product}'.upper()


@cache
def elite_names():
    """{vendor+product: Elite's name} for the names the engine's cards use.

    Only a name some card handles is taken, and only for ids no card handles
    as they are: the engine then finds the card Elite players get.
    """
    try:
        text = DEVICE_MAPPINGS.read_text('utf-8', errors='replace')
    except OSError:
        return {}
    from scripts.bindingsData import supportedDevices
    handled = {key.split('::')[0] for device in supportedDevices.values()
               for key in device['HandledDevices']}
    names = {}
    for match in re.finditer(r'<(\w+)>\s*<PID>([0-9A-Fa-f]{4})</PID>\s*<VID>([0-9A-Fa-f]{4})</VID>', text):
        name, vid_pid = match.group(1), (match.group(3) + match.group(2)).upper()
        if name in handled and vid_pid not in handled:
            names.setdefault(vid_pid, name)
    return names


def device_id(product_name):
    """The engine's id for a joystick product name, None when the name carries no GUID."""
    vid_pid = vendor_product(product_name)
    if vid_pid is None:
        return None
    return SYMBOLIC_NAMES.get(vid_pid) or elite_names().get(vid_pid, vid_pid)


def display_name(product_name):
    """The product name without its GUID and extra spaces, cut to a readable length
    (it comes from the uploaded file and is written on the card)."""
    return ' '.join(_GUID.sub('', product_name or '').split())[:NAME_LENGTH].strip()

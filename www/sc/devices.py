"""Star Citizen joystick names, written as the engine's device ids.

A layout file names each joystick by its DirectInput product name, which
ends with the product GUID: " VKBsim Gladiator EVO R {0200231D-0000-0000-
0000-504944564944}". Its first eight digits are the product id then the
vendor id. Elite Dangerous names the same stick by vendor then product,
231D0200, which is the id the engine knows it by.

Some older controllers are known to the engine only by the symbolic name
Elite Dangerous gives them (T16000M, SaitekX52...). SYMBOLIC_NAMES maps their
vendor and product ids to that name.
"""
import re

# Vendor+product -> name Elite Dangerous uses for the device.
# Only ids checked against a real layout file are listed; the full table
# comes from the game's DeviceMappings.xml (docs/internal/ROADMAP.md, P1).
SYMBOLIC_NAMES = {
    '044FB10A': 'T16000M',          # Thrustmaster T.16000M
    '044FB687': 'T16000MTHROTTLE',  # Thrustmaster TWCS Throttle
}

_GUID = re.compile(r'\{([0-9A-Fa-f]{4})([0-9A-Fa-f]{4})-0000-0000-0000-504944564944\}')


def vendor_product(product_name):
    """'231D0200' from a product name ending with its DirectInput GUID, None otherwise."""
    match = _GUID.search(product_name or '')
    if not match:
        return None
    product, vendor = match.group(1), match.group(2)
    return f'{vendor}{product}'.upper()


def device_id(product_name):
    """The engine's id for a joystick product name, None when the name carries no GUID."""
    vid_pid = vendor_product(product_name)
    if vid_pid is None:
        return None
    return SYMBOLIC_NAMES.get(vid_pid, vid_pid)


def display_name(product_name):
    """The product name without its GUID and extra spaces."""
    return ' '.join(_GUID.sub('', product_name or '').split())

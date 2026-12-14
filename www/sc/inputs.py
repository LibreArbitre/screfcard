"""Star Citizen input names, written as the engine's key names.

A layout file names an input as <device><instance>_<input>: js2_button5,
js1_rotz, js1_hat1_up, kb1_lalt. The engine, built for Elite Dangerous,
calls the same inputs Joy_5, Joy_RZAxis, Joy_POV1Up, Key_LeftAlt.
"""
import re

JOY_AXES = {
    'x': 'Joy_XAxis', 'y': 'Joy_YAxis', 'z': 'Joy_ZAxis',
    'rotx': 'Joy_RXAxis', 'roty': 'Joy_RYAxis', 'rotz': 'Joy_RZAxis',
    # Star Citizen's two sliders are DirectInput's sliders, which Elite
    # Dangerous calls U and V.
    'slider1': 'Joy_UAxis', 'slider2': 'Joy_VAxis',
}

HAT_DIRECTIONS = {'up': 'Up', 'down': 'Down', 'left': 'Left', 'right': 'Right'}

KEYS = {
    'space': 'Key_Space', 'enter': 'Key_Enter', 'escape': 'Key_Escape', 'tab': 'Key_Tab',
    'backspace': 'Key_Backspace', 'insert': 'Key_Insert', 'delete': 'Key_Delete',
    'home': 'Key_Home', 'end': 'Key_End', 'pgup': 'Key_PageUp', 'pgdn': 'Key_PageDown',
    'up': 'Key_UpArrow', 'down': 'Key_DownArrow', 'left': 'Key_LeftArrow', 'right': 'Key_RightArrow',
    'lshift': 'Key_LeftShift', 'rshift': 'Key_RightShift',
    'lctrl': 'Key_LeftControl', 'rctrl': 'Key_RightControl',
    'lalt': 'Key_LeftAlt', 'ralt': 'Key_RightAlt',
    'lwin': 'Key_LeftWindows', 'rwin': 'Key_RightWindows',
    'capslock': 'Key_CapsLock', 'numlock': 'Key_NumLock', 'scrolllock': 'Key_ScrollLock',
    'pause': 'Key_Pause', 'print': 'Key_PrintScreen',
    'comma': 'Key_Comma', 'period': 'Key_Period', 'slash': 'Key_Slash',
    'backslash': 'Key_BackSlash', 'semicolon': 'Key_SemiColon', 'apostrophe': 'Key_Apostrophe',
    'lbracket': 'Key_LeftBracket', 'rbracket': 'Key_RightBracket',
    'minus': 'Key_Minus', 'equals': 'Key_Equals', 'grave': 'Key_Grave',
    'np_add': 'Key_Numpad_Add', 'np_subtract': 'Key_Numpad_Subtract',
    'np_multiply': 'Key_Numpad_Multiply', 'np_divide': 'Key_Numpad_Divide',
    'np_period': 'Key_Numpad_Decimal', 'np_enter': 'Key_Numpad_Enter',
}

MODIFIER_KEYS = frozenset({'lshift', 'rshift', 'lctrl', 'rctrl', 'lalt', 'ralt'})

_TOKEN = re.compile(r'^(js|kb|mo|gp)(\d+)_(.*)$')


def split_input(value):
    """('js', 2, ['button5']) for 'js2_button5'; ('kb', 1, ['lalt', 'w']) for 'kb1_lalt+w'.

    None for an empty input ('js1_ ' clears a binding) or an unreadable one.
    """
    match = _TOKEN.match((value or '').strip())
    if not match:
        return None
    kind, instance, rest = match.group(1), int(match.group(2)), match.group(3).strip()
    if not rest:
        return None
    parts = []
    for part in rest.split('+'):
        part = part.strip()
        inner = _TOKEN.match(part)
        if inner:
            part = inner.group(3).strip()
        if part:
            parts.append(part.lower())
    return (kind, instance, parts) if parts else None


def joystick_key(name):
    """Engine key for a joystick input name, None when unknown."""
    if name in JOY_AXES:
        return JOY_AXES[name]
    match = re.fullmatch(r'button(\d+)', name)
    if match:
        return f'Joy_{int(match.group(1))}'
    match = re.fullmatch(r'hat(\d+)_(up|down|left|right)', name)
    if match:
        return f'Joy_POV{int(match.group(1))}{HAT_DIRECTIONS[match.group(2)]}'
    return None


def keyboard_key(name):
    """Engine key for a keyboard input name, None when unknown (mouse buttons included)."""
    if name in KEYS:
        return KEYS[name]
    if re.fullmatch(r'[a-z0-9]', name):
        return f'Key_{name.upper()}'
    match = re.fullmatch(r'f(\d{1,2})', name)
    if match:
        return f'Key_F{int(match.group(1))}'
    match = re.fullmatch(r'np_(\d)', name)
    if match:
        return f'Key_Numpad_{match.group(1)}'
    return None


def is_axis(key):
    return key.endswith('Axis')


# Mouse and gamepad: no picture of them, they go on a list card, so their key
# is already the label the card writes (scripts.renderer.inputLabel, Text_).
MOUSE_LABELS = {
    'mouse1': 'Left button', 'mouse2': 'Right button', 'mouse3': 'Middle button',
    'mouse4': 'Button 4', 'mouse5': 'Button 5',
    'mwheel_up': 'Wheel up', 'mwheel_down': 'Wheel down',
    'mwheel_left': 'Wheel left', 'mwheel_right': 'Wheel right',
    'maxis_x': 'X axis', 'maxis_y': 'Y axis', 'maxis_z': 'Wheel axis',
}
PAD_LABELS = {
    'a': 'A', 'b': 'B', 'x': 'X', 'y': 'Y', 'back': 'Back', 'start': 'Start',
    'shoulderl': 'LB', 'shoulderr': 'RB', 'triggerl_btn': 'LT', 'triggerr_btn': 'RT',
    'triggerl': 'LT axis', 'triggerr': 'RT axis',
    'thumbl': 'Left stick press', 'thumbr': 'Right stick press',
    'thumblx': 'Left stick X', 'thumbly': 'Left stick Y',
    'thumbrx': 'Right stick X', 'thumbry': 'Right stick Y',
    'thumbl_up': 'Left stick up', 'thumbl_down': 'Left stick down',
    'thumbl_left': 'Left stick left', 'thumbl_right': 'Left stick right',
    'thumbr_up': 'Right stick up', 'thumbr_down': 'Right stick down',
    'thumbr_left': 'Right stick left', 'thumbr_right': 'Right stick right',
    'dpad_up': 'D-pad up', 'dpad_down': 'D-pad down', 'dpad_left': 'D-pad left', 'dpad_right': 'D-pad right',
}


def mouse_key(name):
    """'Text_Middle button' for mouse3."""
    return 'Text_' + MOUSE_LABELS.get(name, name.replace('_', ' '))


def pad_key(name):
    """'Text_D-pad up' for dpad_up."""
    return 'Text_' + PAD_LABELS.get(name, name.replace('_', ' '))

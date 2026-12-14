"""Star Citizen support for screfcard.

A Star Citizen layout file is translated into the engine's own vocabulary
(Elite Dangerous device ids and key names), so the shared renderer, the
controller templates and the published photo cards draw it unchanged:

    inputs.py     game input names -> engine key names
    devices.py    joystick product names -> engine device ids
    catalogue.py  actions -> command entries (label, group, colour)
    parser.py     layout file -> (physical keys, modifiers, devices)
"""

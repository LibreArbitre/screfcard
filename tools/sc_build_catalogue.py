#!/usr/bin/env python3
"""Build the Star Citizen action catalogue (www/sc/data/actions.json).

Inputs, from SC Profile Editor by Osiris DevWorks (MIT):
  UNBIND_ALL.xml        every bindable action of the game, by actionmap
  label_overrides.json  short labels for the most used actions

    python tools/sc_build_catalogue.py UNBIND_ALL.xml label_overrides.json

The catalogue keeps, for each action name, its actionmap, its order in the
game's list and a short label: the override when there is one, otherwise a
label made from the action name. An action that appears in several actionmaps
keeps the first one. Card groups and colours are decided in www/sc/catalogue.py,
not here, so they can change without rebuilding this file.
"""
import json
import sys
from pathlib import Path

from lxml import etree

OUT = Path(__file__).resolve().parent.parent / 'www' / 'sc' / 'data' / 'actions.json'

PREFIXES = ('v_', 'pc_', 'ui_', 'foip_', 'mobiglas_')

# Words written differently on a card than in the action name
WORDS = {
    'ifcs': 'IFCS', 'esp': 'ESP', 'gsafe': 'G-safe', 'comstab': 'COMSTAB',
    'hud': 'HUD', 'mfd': 'MFD', 'ui': 'UI', 'ads': 'ADS', 'eva': 'EVA',
    'qdrive': 'quantum drive', 'atc': 'ATC', 'vtol': 'VTOL', 'cm': 'countermeasure',
    'fwd': 'next', 'back': 'previous', 'abs': '(absolute)', 'rel': '(relative)',
    'inc': 'increase', 'dec': 'decrease', 'max': 'max', 'min': 'min',
    'fov': 'FOV', 'pip': 'PIP', 'lmb': 'left click', 'rmb': 'right click',
}


def label_from_name(name):
    """A readable label from an action name: v_toggle_landing_system -> Toggle landing system."""
    for prefix in PREFIXES:
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    words = [WORDS.get(w, w) for w in name.split('_') if w]
    if not words:
        return name
    text = ' '.join(words)
    return text[0].upper() + text[1:]


def build(unbind_xml, overrides_json):
    tree = etree.parse(str(unbind_xml), etree.XMLParser(resolve_entities=False))
    overrides = {k: v for k, v in json.loads(Path(overrides_json).read_text('utf-8')).items()
                 if not k.startswith('_')}
    actions = {}
    order = 0
    for actionmap in tree.getroot().iter('actionmap'):
        map_name = actionmap.get('name', '')
        for action in actionmap.iter('action'):
            name = action.get('name')
            if not name or name in actions:
                continue
            order += 1
            actions[name] = {
                'map': map_name,
                'order': order,
                'label': overrides.get(name) or label_from_name(name),
            }
    return actions


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    actions = build(argv[1], argv[2])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        '_source': 'Action list and short labels from SC Profile Editor by Osiris DevWorks '
                   '(MIT, https://github.com/Osiris-DevWorks/sc-profile-editor); '
                   'other labels made from the action names by tools/sc_build_catalogue.py',
        'actions': actions,
    }
    OUT.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + '\n', 'utf-8')
    print(f'{len(actions)} actions written to {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

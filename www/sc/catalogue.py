"""Star Citizen actions, as entries of the engine's command catalogue.

The engine expects, for each command, the fields of controlsData.controls:
Group (card group, filtered and coloured), Category (the other colouring),
Order, Name (the text drawn), Type and HideIfSameAs.

The action list and labels come from data/actions.json
(tools/sc_build_catalogue.py). The game's 49 actionmaps are folded here into
the groups a card shows.
"""
import json
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / 'data' / 'actions.json'
EXTRA = DATA.with_name('actions_extra.json')

# Card group -> (actionmaps, category, colour). Order = order of the groups
# on the upload form and in the legend.
GROUPS = {
    'Flight':           (('spaceship_movement', 'IFCS_controls'), 'Navigation', '#66BB6A'),
    'Quantum & docking': (('spaceship_quantum', 'spaceship_docking'), 'Navigation', '#26C6DA'),
    'Weapons':          (('spaceship_weapons', 'spaceship_missiles', 'spaceship_auto_weapons',
                          'turret_movement', 'turret_advanced'), 'Combat', '#EF5350'),
    'Targeting':        (('spaceship_targeting', 'spaceship_targeting_advanced',
                          'spaceship_target_hailing', 'spaceship_radar'), 'Combat', '#FFA726'),
    'Power & defence':  (('spaceship_power', 'spaceship_defensive'), 'Combat', '#42A5F5'),
    'Scanning':         (('spaceship_scanning',), 'General', '#D4E157'),
    'Mining & salvage': (('spaceship_mining', 'spaceship_salvage', 'mining', 'tractor_beam'),
                         'General', '#FFCA28'),
    'Cockpit':          (('seat_general', 'spaceship_general', 'vehicle_mfd', 'spaceship_hud',
                          'lights_controller', 'vehicle_mobiglas'), 'General', '#26A69A'),
    'Camera':           (('spaceship_view', 'flycam', 'view_director_mode', 'spectator',
                          'player_input_optical_tracking'), 'UI', '#FF7043'),
    'Ground vehicle':   (('vehicle_general', 'vehicle_driver'), 'Navigation', '#29B6F6'),
    'On foot':          (('player', 'prone', 'zero_gravity_eva', 'zero_gravity_traversal',
                          'incapacitated', 'player_emotes', 'player_choice', 'hacking',
                          'stopwatch'), 'General', '#F48FB1'),
    'Interface':        (('mapui', 'default', 'ui_textfield', 'ui_notification',
                          'character_customizer'), 'UI', '#AB47BC'),
    'Misc':             ((), 'General', '#78909C'),
}

# How an activation mode is written after the action's label on the card.
# Modes absent from this table (press, all, the 'quicker' variants...) are
# the usual press and add nothing.
MODE_LABELS = {
    'tap': 'tap', 'tap_quicker': 'tap',
    'double_tap': 'double tap', 'double_tap_nonblocking': 'double tap',
    'delayed_press': 'long press', 'delayed_press_medium': 'long press',
    'delayed_press_long': 'long press',
    'hold': 'hold', 'hold_no_retrigger': 'hold', 'delayed_hold': 'hold',
    'delayed_hold_long': 'hold', 'delayed_hold_no_retrigger': 'hold',
    'hold_toggle': 'hold toggle', 'smart_toggle': 'toggle',
}

GROUP_OF_MAP = {m: group for group, (maps, _, _) in GROUPS.items() for m in maps}
ALL_GROUPS = tuple(GROUPS)

# Actions read as an axis even when bound to a button pair elsewhere
_AXIS_WORDS = ('pitch', 'yaw', 'roll', 'strafe_lateral', 'strafe_vertical',
               'strafe_longitudinal', 'throttle_abs', '_abs')


@cache
def _actions():
    """actions.json, plus the actions players' layouts use that it lacks
    (data/actions_extra.json, kept apart so a rebuild does not lose them)."""
    actions = dict(json.loads(EXTRA.read_text('utf-8'))['actions'])
    actions.update(json.loads(DATA.read_text('utf-8'))['actions'])
    return actions


def _entry(name, info):
    group = GROUP_OF_MAP.get(info.get('map'), 'Misc')
    analogue = any(word in name for word in _AXIS_WORDS) and not name.endswith(('_up', '_down',
                                                                                 '_left', '_right'))
    return {
        'Group': group,
        'Category': GROUPS[group][1],
        'Order': info.get('order', 9999),
        'Name': info.get('label') or name,
        'Type': 'Analogue' if analogue else 'Digital',
        'HideIfSameAs': [],
    }


class Catalogue(dict):
    """Command entries by action name; an action missing from the list (renamed
    or added by a patch) still gets an entry, in Misc, under a label made from
    its name, and is remembered in .unknown."""

    def __init__(self):
        super().__init__((name, _entry(name, info)) for name, info in _actions().items())
        self.unknown = set()

    def get(self, name, default=None):
        """Entry of an action; 'action.mode' gives the action's entry with the
        activation mode after its label (sc/parser.py)."""
        if not name:
            return default
        action, _, mode = name.partition('.')
        if action in self:
            entry = self[action]
        else:
            self.unknown.add(action)
            entry = {'Group': 'Misc', 'Category': 'General', 'Order': 9999,
                     'Name': label_from_name(action), 'Type': 'Digital', 'HideIfSameAs': []}
        if mode:
            entry = {**entry, 'Name': f"{entry['Name']} ({MODE_LABELS.get(mode, mode.replace('_', ' '))})"}
        return entry


PREFIXES = ('v_', 'pc_', 'ui_', 'foip_', 'mobiglas_')

# Words written differently on a card than in the action name
WORDS = {
    'ifcs': 'IFCS', 'esp': 'ESP', 'gsafe': 'G-safe', 'comstab': 'COMSTAB',
    'hud': 'HUD', 'mfd': 'MFD', 'ui': 'UI', 'ads': 'ADS', 'eva': 'EVA', 'scm': 'SCM',
    'qdrive': 'quantum drive', 'atc': 'ATC', 'vtol': 'VTOL', 'cm': 'countermeasure',
    'fwd': 'next', 'back': 'previous', 'abs': '(absolute)', 'rel': '(relative)',
    'inc': 'increase', 'dec': 'decrease',
    'fov': 'FOV', 'pip': 'PIP', 'lmb': 'left click', 'rmb': 'right click',
}


PRESS_WORDS = {'short': 'tap', 'long': 'long press'}


def label_from_name(name):
    """A readable label from an action name: v_toggle_landing_system -> Toggle landing system.

    Also used by tools/sc_build_catalogue.py, for actions without a short label."""
    for prefix in PREFIXES:
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    words = [w for w in name.split('_') if w]
    if not words:
        return name
    # Actions split by press length end with short / long (mfd_..._long)
    press = PRESS_WORDS.get(words[-1]) if len(words) > 1 else None
    if press:
        words = words[:-1]
    text = ' '.join(WORDS.get(w, w) for w in words)
    if press:
        text = f'{text} ({press})'
    return text[0].upper() + text[1:]


@cache
def catalogue():
    return Catalogue()


def register_styles():
    """Give the shared renderer a colour for each Star Citizen group."""
    from wand.color import Color

    from scripts.styles import groupStyles
    from scripts.utils import getFontPath
    for group, (_, _, colour) in GROUPS.items():
        groupStyles.setdefault(group, {'Color': Color(colour),
                                       'Font': getFontPath('Regular', 'Normal')})
    # the keyboard legend lists Star Citizen's groups, not Elite's
    from scripts import renderer
    renderer.LEGEND_GROUPS = list(GROUPS) + ['Modifier']
    renderer.LEGEND_CATEGORIES = sorted({category for _, category, _ in GROUPS.values()})

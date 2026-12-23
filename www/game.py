"""Which game this instance serves.

The engine reads a bindings file into (physical keys, modifiers, devices)
keyed with Elite Dangerous identifiers, then draws the cards. A game profile
says how to get there from that game's own file, and which parts of the site
apply to it.

GAME selects the profile when the application starts:

    GAME=ed   Elite Dangerous (default: EDRefCard's behaviour, unchanged)
    GAME=sc   Star Citizen (screfcard, www/sc/)

An unknown value stops the application at start-up rather than serving the
wrong game.
"""
import os
import re
from dataclasses import dataclass
from importlib import import_module

DEFAULT_GAME = 'ed'
_DEVICE_ATTR = re.compile(r'\bDevice="([^"]+)"')

# Parts of the site built on the Elite Dangerous command catalogue
# (controlsData): a game enables each one once its own catalogue supports it.
CATALOGUE_FEATURES = frozenset({
    'card_search',         # /search and similar cards
    'command_popularity',  # unbound commands and friends' ideas
    'transpose',           # /transpose
    'whats_new',           # What's new, per controller
    'live_import',         # import of the historical edrefcard.info cards
    'unknown_report',      # weekly comparison of the unknown controllers by usage
})


def _resolve(path):
    module, _, name = path.partition(':')
    return getattr(import_module(module), name)


@dataclass(frozen=True)
class GameProfile:
    id: str
    name: str                   # the game, as players name it
    site_name: str              # the site, in titles and on the cards
    upload_suffixes: tuple      # accepted bindings file names
    features: frozenset = frozenset()
    reader: str = ''            # 'module:function' with parseBindings' signature
    titler: str = ''            # 'module:function', bindings text -> title or None
    form_groups: str = ''       # 'module:function', upload form -> display groups
    all_groups: str = ''        # 'module:NAME', every display group
    setup: str = ''             # 'module:function' run once at start-up
    templates: str = ''         # folder of templates overriding www/templates
    namer: str = ''             # 'module:function', bindings text -> {'device::index': name}
    list_only: tuple = ()       # devices that only ever get a list card (no notice, no report)
    hardware: str = ''          # 'module:function', bindings text -> hardware ids it names
    drawing: tuple = ()         # files that take part in drawing its cards, relative to www

    def accepts(self, filename):
        """True when a bindings file of this name can be read for this game."""
        return bool(filename) and filename.lower().endswith(self.upload_suffixes)

    def has(self, feature):
        return feature in self.features

    def read(self, run_id, text, display_groups, errors):
        """(physical keys, modifiers, devices) from this game's bindings file."""
        return _resolve(self.reader)(run_id, text, display_groups, errors)

    def title(self, text):
        """The name the player gave the bindings, None when there is none."""
        return _resolve(self.titler)(text)

    def device_names(self, text):
        """Names of the controllers as the bindings file gives them ({} when it has none)."""
        if not self.namer:
            return {}
        try:
            return _resolve(self.namer)(text) or {}
        except Exception:
            return {}

    def hardware_ids(self, text):
        """Ids of the controllers a bindings file names: its cached cards are drawn
        again when the photo card or the alias of one of them changes."""
        if self.hardware:
            return _resolve(self.hardware)(text)
        return set(_DEVICE_ATTR.findall(text))

    def display_groups(self, form):
        """Display groups chosen on the upload form."""
        return _resolve(self.form_groups)(form)

    def every_group(self):
        return list(_resolve(self.all_groups))

    def prepare(self, app):
        """Start-up work of this game on the application (colours of its card
        groups, its own favicon...)."""
        if self.setup:
            _resolve(self.setup)(app)


def ed_title(text):
    """PresetName of an Elite Dangerous bindings file, unless it is a generic one."""
    match = re.search(r'PresetName="([^"]+)"', text or '')
    if match and match.group(1) not in ('Custom', 'Empty', ''):
        return match.group(1)
    return None


def sc_form_groups(form):
    """Star Citizen groups ticked on the upload form (scgroup), every group
    when the form has no such field (API, older form)."""
    from sc.catalogue import ALL_GROUPS
    if not hasattr(form, 'getlist') or 'scgroup' not in form:
        return list(ALL_GROUPS)
    chosen = set(form.getlist('scgroup'))
    return [group for group in ALL_GROUPS if group in chosen]


ED = GameProfile(
    id='ed',
    name='Elite Dangerous',
    site_name='EDRefCard',
    upload_suffixes=('.binds',),
    features=CATALOGUE_FEATURES,
    reader='scripts.parser:parseBindings',
    titler='game:ed_title',
    form_groups='scripts.parser:parseFormData',
    all_groups='scripts.parser:ALL_DISPLAY_GROUPS',
)

SC = GameProfile(
    id='sc',
    name='Star Citizen',
    site_name='SCRefCard',
    upload_suffixes=('.xml',),
    # list_cards: a card listing the bindings of each controller no card draws
    features=frozenset({'list_cards'}),
    reader='sc.parser:parse',
    titler='sc.parser:profile_name',
    form_groups='game:sc_form_groups',
    all_groups='sc.catalogue:ALL_GROUPS',
    setup='sc.site:setup',
    templates='sc/templates',
    namer='sc.parser:device_names',
    list_only=('SCMouse', 'SCGamepad'),
    hardware='sc.parser:hardware_ids',
    drawing=('game.py', 'sc/*.py', 'sc/data/*.json', 'sc/translations/*.po'),
)

PROFILES = {profile.id: profile for profile in (ED, SC)}


def profile_for(game_id):
    """The profile named by game_id (case and spaces ignored)."""
    key = (game_id or DEFAULT_GAME).strip().lower() or DEFAULT_GAME
    try:
        return PROFILES[key]
    except KeyError:
        known = ', '.join(sorted(PROFILES))
        raise ValueError(f'GAME={game_id!r} is not a known game (known: {known})') from None


def current():
    """The profile this instance serves, from the GAME environment variable."""
    return profile_for(os.environ.get('GAME'))

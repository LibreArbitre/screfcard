"""Which game this instance serves.

The engine reads a bindings file into (physical keys, modifiers, devices)
keyed with Elite Dangerous identifiers, then draws the cards. A game profile
says how to get there from that game's own file, and which parts of the site
apply to it.

GAME selects the profile when the application starts:

    GAME=ed   Elite Dangerous (default: EDRefCard's behaviour, unchanged)

An unknown value stops the application at start-up rather than serving the
wrong game.
"""
import os
from dataclasses import dataclass

DEFAULT_GAME = 'ed'

# Parts of the site built on the Elite Dangerous command catalogue
# (controlsData): a game enables each one once its own catalogue supports it.
CATALOGUE_FEATURES = frozenset({
    'card_search',         # /search and similar cards
    'command_popularity',  # unbound commands and friends' ideas
    'transpose',           # /transpose
    'whats_new',           # What's new, per controller
    'live_import',         # import of the historical edrefcard.info cards
})


@dataclass(frozen=True)
class GameProfile:
    id: str
    name: str                   # the game, as players name it
    site_name: str              # the site, in titles and on the cards
    upload_suffixes: tuple      # accepted bindings file names
    features: frozenset = frozenset()

    def accepts(self, filename):
        """True when a bindings file of this name can be read for this game."""
        return bool(filename) and filename.lower().endswith(self.upload_suffixes)

    def has(self, feature):
        return feature in self.features


ED = GameProfile(
    id='ed',
    name='Elite Dangerous',
    site_name='EDRefCard',
    upload_suffixes=('.binds',),
    features=CATALOGUE_FEATURES,
)

PROFILES = {profile.id: profile for profile in (ED,)}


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

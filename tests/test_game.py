"""Game profiles: Elite Dangerous by default, unknown games refused."""
import os
import unittest
from unittest.mock import patch

import game


class GameProfileTests(unittest.TestCase):
    def test_elite_dangerous_by_default(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('GAME', None)
            self.assertIs(game.current(), game.ED)

    def test_empty_value_means_default(self):
        with patch.dict(os.environ, {'GAME': '  '}):
            self.assertIs(game.current(), game.ED)

    def test_case_and_spaces_ignored(self):
        self.assertIs(game.profile_for(' ED '), game.ED)

    def test_star_citizen_by_name(self):
        with patch.dict(os.environ, {'GAME': 'sc'}):
            self.assertIs(game.current(), game.SC)

    def test_unknown_game_refused(self):
        with patch.dict(os.environ, {'GAME': 'eve'}):
            with self.assertRaisesRegex(ValueError, "GAME='eve'"):
                game.current()

    def test_elite_keeps_every_catalogue_feature(self):
        for feature in game.CATALOGUE_FEATURES:
            self.assertTrue(game.ED.has(feature), feature)

    def test_elite_accepts_binds_files_only(self):
        self.assertTrue(game.ED.accepts('Custom.4.2.binds'))
        self.assertTrue(game.ED.accepts('CUSTOM.BINDS'))
        self.assertFalse(game.ED.accepts('layout_test_exported.xml'))
        self.assertFalse(game.ED.accepts(''))
        self.assertFalse(game.ED.accepts(None))


if __name__ == '__main__':
    unittest.main()

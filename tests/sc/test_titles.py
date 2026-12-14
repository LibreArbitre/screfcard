"""Card backgrounds without "Elite: Dangerous" in their title (www/sc/titles.py)."""
import re
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from sc import titles
from scripts import renderer

WWW = Path(__file__).resolve().parents[2] / 'www'


def _templates():
    source = (WWW / 'scripts' / 'bindingsData.py').read_text('utf-8')
    return set(re.findall(r"'Template': '([^']+)'", source)) | {'keyboard', 'keyboard-layout'}


class TableTests(unittest.TestCase):
    def test_every_template_is_sorted(self):
        # A template EDRefCard adds: look at its title, then list it in PREFIXES or NO_PREFIX
        listed = set(titles.PREFIXES) | titles.NO_PREFIX
        self.assertEqual(sorted(_templates() - listed), [])
        self.assertEqual(set(titles.PREFIXES) & titles.NO_PREFIX, set())

    def test_checked_images_are_unchanged(self):
        # EDRefCard changed one of them: check its new title, then update its hash
        for name, checked in titles.PREFIXES.items():
            self.assertEqual(titles.digest(WWW / 'res' / f'{name}.jpg'), checked, name)


class RetitleTests(unittest.TestCase):
    def test_keyboard_title_starts_where_elite_was(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'keyboard.jpg'
            self.assertTrue(titles.retitle(WWW / 'res' / 'keyboard.jpg', out))
            before = Image.open(WWW / 'res' / 'keyboard.jpg').convert('L').crop((0, 0, 3840, 260))
            after = Image.open(out).convert('L').crop((0, 0, 3840, 260))
            ink = lambda img: img.point(lambda v: 255 if v < titles.INK else 0).getbbox()
            self.assertAlmostEqual(ink(after)[0], ink(before)[0], delta=6)   # same left margin
            self.assertLess(ink(after)[2], ink(before)[2] - 900)               # "Elite: Dangerous " is gone
            # the rest of the card is untouched (but for the JPEG re-encoding)
            below = lambda path: Image.open(path).convert('L').crop((0, 300, 3840, 2160))
            diff = ImageChops.difference(below(out), below(WWW / 'res' / 'keyboard.jpg'))
            self.assertLess(diff.getextrema()[1], 60)

    def test_hook_caches_and_skips(self):
        with tempfile.TemporaryDirectory() as folder:
            hook = titles.template_for(folder)
            path = hook('keyboard.jpg')
            self.assertTrue(path and Path(path).is_file())
            self.assertEqual(hook('keyboard.jpg'), path)
            self.assertIsNone(hook('vpc-alpha-left.jpg'))      # no Elite in that title
            self.assertIsNone(hook('no-such-template.jpg'))

    def test_every_card_drawn_on_a_template_asks_the_overrides(self):
        import inspect
        for function in (renderer.createKeyboardImage, renderer.createKeyboardLayoutImage,
                         renderer.createHOTASImage):
            self.assertIn('_template_override(', inspect.getsource(function), function.__name__)

    def test_keyboard_legend_lists_star_citizen_groups(self):
        import inspect
        from sc import catalogue
        self.assertIn('LEGEND_GROUPS', inspect.getsource(renderer._writeKeyboardLayout))
        saved = renderer.LEGEND_GROUPS, renderer.LEGEND_CATEGORIES
        try:
            try:
                catalogue.register_styles()
            except ImportError:   # no ImageMagick here: the lists are set from the same table
                self.skipTest('wand not available')
            self.assertEqual(renderer.LEGEND_GROUPS, list(catalogue.GROUPS) + ['Modifier'])
            self.assertNotIn('SRV', renderer.LEGEND_GROUPS)
        finally:
            renderer.LEGEND_GROUPS, renderer.LEGEND_CATEGORIES = saved

    def test_renderer_uses_a_hook_first(self):
        saved = list(renderer.TEMPLATE_OVERRIDES)
        try:
            renderer.TEMPLATE_OVERRIDES[:] = [lambda name: '/x/' + name if name == 'a.jpg' else None]
            self.assertEqual(renderer._template_override('a.jpg'), '/x/a.jpg')
            self.assertIsNone(renderer._template_override('b.jpg'))

            def broken(name):
                raise ValueError('boom')
            renderer.TEMPLATE_OVERRIDES[:] = [broken]
            self.assertIsNone(renderer._template_override('a.jpg'))   # the original is used
        finally:
            renderer.TEMPLATE_OVERRIDES[:] = saved


if __name__ == '__main__':
    unittest.main()

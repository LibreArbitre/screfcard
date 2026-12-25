"""The Star Citizen site rewrites the few Elite words of the shared pages."""
import unittest
from pathlib import Path

from sc import site

TEMPLATES = Path(__file__).resolve().parents[2] / 'www' / 'templates'


class RewriteTests(unittest.TestCase):
    def test_every_rewritten_text_is_still_in_its_shared_template(self):
        # Fails when EDRefCard changes one of these texts: update sc/site.py then.
        for template, text, _, _ in site.REWRITES:
            source = (TEMPLATES / template).read_text('utf-8')
            self.assertIn(text, ' '.join(source.split()), f'{template}: {text!r}')

    def test_inputs_a_controller_lacks_are_not_blamed_on_a_preset(self):
        # Fails when EDRefCard rewords the notice: update site.EXTRA_INPUTS and sc/translations.
        import notices
        stored = notices.coverage_notice('1532022B', 'Razer Tartarus V2', ['Joy_7'], extra=True)
        self.assertIn(site.EXTRA_INPUTS[0], stored)
        out = site.rewrite(stored)
        self.assertIn('Star Citizen numbers the controllers', out)
        self.assertNotIn('nothing to report', out)

    def test_download_keeps_the_game_file_name(self):
        template, text = site.DOWNLOAD
        self.assertIn(text, (TEMPLATES / template).read_text('utf-8'))
        html = '<a href="https://x/configs/ab/ab-card.binds" class="btn-secondary" download>'
        self.assertIn('download="layout_ab-card_exported.xml">', site.rewrite(html))
        tracked = html.replace(' download>', ' download data-umami-event="download-binds">')
        self.assertIn('download="layout_ab-card_exported.xml" data-umami-event="download-binds">',
                      site.rewrite(tracked))

    def test_title_and_words(self):
        html = ('<title>EDRefCard - Elite: Dangerous Reference Card Generator</title>'
                '<h1>EDRefCard</h1><a href="x">💾 Download .binds</a>')
        out = site.rewrite(html)
        self.assertIn('<title>SCRefCard - Star Citizen Reference Card Generator</title>', out)
        self.assertIn('<h1>SCRefCard</h1>', out)
        self.assertIn('Download layout file', out)

    def test_card_addresses_of_this_site_are_left_alone(self):
        html = ('https://dev.sc.edrefcard.info/binds/abc and (edrefcard.info/binds/'
                '<strong>custom</strong>)')
        out = site.rewrite(html)
        self.assertIn('https://dev.sc.edrefcard.info/binds/abc', out)
        self.assertIn('(sc.edrefcard.info/binds/<strong>', out)

    def test_backslashes_of_the_folder_survive(self):
        out = site.rewrite('You can replace your existing custom binds file with the downloaded '
                           '.binds file to use these\n                    controls.')
        self.assertIn('StarCitizen\\LIVE\\user\\client\\0\\controls\\mappings', out)

    def test_links_to_edrefcard_itself_are_kept(self):
        html = '<a href="https://edrefcard.info/">EDRefCard</a> · built on EDRefCard'
        self.assertEqual(site.rewrite(html), html)


if __name__ == '__main__':
    unittest.main()


class HeroTests(unittest.TestCase):
    def test_one_image_a_day_in_turn(self):
        import datetime
        names = ['a.jpg', 'b.jpg', 'c.jpg']
        day = datetime.date(2026, 12, 14)
        picks = [site.hero_of(day + datetime.timedelta(days=i), names) for i in range(6)]
        self.assertEqual(sorted(set(picks)), names)
        self.assertEqual(picks[:3], picks[3:])
        self.assertEqual(site.hero_of(day, names), site.hero_of(day, names))

    def test_no_image_no_banner(self):
        import datetime
        self.assertIsNone(site.hero_of(datetime.date.today(), []))


class ElitePagesTests(unittest.TestCase):
    def test_elite_only_pages_and_links(self):
        self.assertEqual(site.ELITE_ONLY_PAGES, {'/changelog', '/transpose', '/search'})
        base = (TEMPLATES.parent / 'sc' / 'templates' / 'base.html').read_text('utf-8')
        self.assertNotIn('/changelog', base)
        # the shared links to them hang on the game's features
        self.assertIn("game.has('card_search')", (TEMPLATES / 'list.html').read_text('utf-8'))
        self.assertIn("game.has('transpose')", (TEMPLATES / 'refcard.html').read_text('utf-8'))


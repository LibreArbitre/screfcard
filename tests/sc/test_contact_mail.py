"""Contact mails of the Star Citizen site say so, for one mailbox shared with EDRefCard."""
import os
import unittest
from unittest.mock import patch

import contact

SETTINGS = {'user': 'mailbox@example.test', 'to': 'mailbox+sc@example.test'}
VALUES = {'subject': 'controller', 'email': 'citizen@example.org', 'card': 'layout-test-exported',
          'message': 'My stick is missing.'}


class ScContactMailTests(unittest.TestCase):
    def build(self, game_id):
        with patch.dict(os.environ, {'GAME': game_id}):
            return contact.build_message(dict(VALUES), SETTINGS, '127.0.0.1', 'test-agent')

    def test_star_citizen_mail_names_its_site_and_links_its_card(self):
        msg = self.build('sc')
        self.assertTrue(msg['Subject'].startswith('[SCRefCard] '), msg['Subject'])
        self.assertIn('SCRefCard contact form', msg['From'])
        self.assertEqual(msg['To'], 'mailbox+sc@example.test')
        self.assertIn('https://sc.edrefcard.info/binds/layout-test-exported', msg.get_content())

    def test_elite_mail_is_unchanged(self):
        msg = self.build('ed')
        self.assertTrue(msg['Subject'].startswith('[EDRefCard] '), msg['Subject'])
        self.assertIn('EDRefCard contact form', msg['From'])
        self.assertIn('https://edrefcard.info/binds/layout-test-exported', msg.get_content())


if __name__ == '__main__':
    unittest.main()

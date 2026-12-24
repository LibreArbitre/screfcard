"""Copy of the published photo cards between two sites (tools/photo_cards.py)."""
import importlib.util
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('photo_cards', ROOT / 'tools' / 'photo_cards.py')
photo_cards = importlib.util.module_from_spec(spec)
spec.loader.exec_module(photo_cards)

SCHEMA = '''
CREATE TABLE controller_mappings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT NOT NULL UNIQUE,
    device_name TEXT NOT NULL, template_name TEXT NOT NULL, image_filename TEXT NOT NULL,
    image_width INTEGER NOT NULL, image_height INTEGER NOT NULL, mapping_json TEXT NOT NULL,
    created_at TIMESTAMP, updated_at TIMESTAMP, status TEXT, updated_by TEXT,
    published_snapshot TEXT, has_draft INTEGER NOT NULL DEFAULT 0);
CREATE TABLE legacy_device_aliases (
    device_id TEXT PRIMARY KEY, legacy_key TEXT NOT NULL, created_at TIMESTAMP, created_by TEXT);
'''


@contextmanager
def connect(db):
    """A connection that commits and closes (Windows keeps open files locked)."""
    with closing(sqlite3.connect(db)) as conn, conn:
        yield conn


def site(folder):
    folder.mkdir()
    (folder / 'controllers').mkdir()
    db = folder / 'site.db'
    with connect(db) as conn:
        conn.executescript(SCHEMA)
    return db, folder / 'controllers'


def add_mapping(db, device_id, status='published', image='stick'):
    mapping = json.dumps({'title': device_id, 'image': image, 'boxes': []})
    snapshot = json.dumps({'mapping_json': mapping}) if status == 'published' else None
    with connect(db) as conn:
        conn.execute('INSERT INTO controller_mappings (device_id, device_name, template_name, '
                     'image_filename, image_width, image_height, mapping_json, status, '
                     'published_snapshot, has_draft) VALUES (?,?,?,?,?,?,?,?,?,?)',
                     (device_id, device_id, image, f'{image}.jpg', 10, 10, mapping, status,
                      snapshot, 1))


def device_ids(db):
    with connect(db) as conn:
        return sorted(r[0] for r in conn.execute('SELECT device_id FROM controller_mappings'))


class PhotoCardCopyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.src_db, self.src_images = site(root / 'source')
        self.dst_db, self.dst_images = site(root / 'target')
        self.archive = root / 'cards.tar.gz'
        add_mapping(self.src_db, '231D0129', image='gunfighter')
        add_mapping(self.src_db, '231D9999', status='draft', image='draft')
        (self.src_images / 'gunfighter.jpg').write_bytes(b'jpeg')
        (self.src_images / 'draft.jpg').write_bytes(b'draft')
        with connect(self.src_db) as conn:
            conn.execute("INSERT INTO legacy_device_aliases VALUES ('231D0200', 'Gladiator', NULL, 'admin')")

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *args):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(photo_cards.main([str(a) for a in args]), 0)
        return out.getvalue()

    def copy(self, *extra):
        self.run_tool('export', '--db', self.src_db, '--images', self.src_images, self.archive)
        return self.run_tool('import', '--db', self.dst_db, '--images', self.dst_images,
                             *extra, self.archive)

    def test_published_cards_and_images_are_copied_drafts_are_not(self):
        self.copy()
        self.assertEqual(device_ids(self.dst_db), ['231D0129'])
        self.assertEqual((self.dst_images / 'gunfighter.jpg').read_bytes(), b'jpeg')
        self.assertFalse((self.dst_images / 'draft.jpg').exists())
        with connect(self.dst_db) as conn:
            self.assertEqual(conn.execute('SELECT has_draft FROM controller_mappings').fetchone()[0], 0)
            self.assertEqual(conn.execute('SELECT legacy_key FROM legacy_device_aliases').fetchone()[0],
                             'Gladiator')

    def test_existing_cards_are_kept_unless_replaced(self):
        add_mapping(self.dst_db, '231d0129', image='mine')
        self.assertIn('kept 1', self.copy())
        with connect(self.dst_db) as conn:
            self.assertEqual(conn.execute('SELECT template_name FROM controller_mappings').fetchone()[0],
                             'mine')
        self.assertIn('replaced 1', self.copy('--replace'))

    def touch(self, db, device_id, updated_at, image=None):
        with connect(db) as conn:
            conn.execute('UPDATE controller_mappings SET updated_at = ? WHERE device_id = ?',
                         (updated_at, device_id))
            if image:
                conn.execute('UPDATE controller_mappings SET template_name = ? WHERE device_id = ?',
                             (image, device_id))

    def template(self):
        with connect(self.dst_db) as conn:
            return conn.execute('SELECT template_name FROM controller_mappings').fetchone()[0]

    def test_newer_updates_a_card_the_source_changed_since(self):
        self.touch(self.src_db, '231D0129', '2026-12-14 10:00:00')
        self.copy()
        self.touch(self.src_db, '231D0129', '2026-12-15 09:00:00', image='retouched')
        out = self.copy('--newer')
        self.assertIn('replaced 1', out)
        self.assertIn('updated  231D0129', out)
        self.assertEqual(self.template(), 'retouched')

    def test_newer_keeps_a_card_the_source_did_not_change(self):
        self.touch(self.src_db, '231D0129', '2026-12-14 10:00:00')
        self.copy()
        self.touch(self.dst_db, '231D0129', '2026-12-14 10:00:00', image='mine')
        self.assertIn('replaced 0', self.copy('--newer'))
        self.assertEqual(self.template(), 'mine')

    def test_dry_run_lists_changes_and_writes_nothing(self):
        before = self.dst_db.read_bytes()
        out = self.copy('--dry-run')
        self.assertIn('would import 1 mappings', out)
        self.assertIn('added    231D0129', out)
        self.assertEqual(self.dst_db.read_bytes(), before)
        self.assertFalse((self.dst_images / 'gunfighter.jpg').exists())

    def test_a_card_the_target_engine_refuses_is_not_imported(self):
        add_mapping(self.src_db, '231D0204', image='sem')
        (self.src_images / 'sem.jpg').write_bytes(b'jpeg')
        self.run_tool('export', '--db', self.src_db, '--images', self.src_images, self.archive)

        def validator(mapping):
            return 'unknown field' if mapping['title'] == '231D0204' else None
        with redirect_stdout(StringIO()) as out:
            photo_cards.import_(self.dst_db, self.dst_images, self.archive, validator=validator)
        self.assertIn('refused 1', out.getvalue())
        self.assertIn('refused  231D0204', out.getvalue())
        self.assertEqual(device_ids(self.dst_db), ['231D0129'])

    def test_a_keyboard_card_waits_for_an_engine_that_can_fill_it(self):
        mapping = json.dumps({'title': 'Tartarus', 'image': 'keypad', 'boxes': [], 'reads_keyboard': True})
        add_mapping(self.src_db, '1532022B', image='keypad')
        with connect(self.src_db) as conn:
            conn.execute("UPDATE controller_mappings SET published_snapshot = ? WHERE device_id = '1532022B'",
                         (json.dumps({'mapping_json': mapping}),))
        (self.src_images / 'keypad.jpg').write_bytes(b'jpeg')
        self.run_tool('export', '--db', self.src_db, '--images', self.src_images, self.archive)
        with redirect_stdout(StringIO()) as out:
            photo_cards.import_(self.dst_db, self.dst_images, self.archive, keyboard_cards=False)
        self.assertEqual(device_ids(self.dst_db), ['231D0129'])
        self.assertFalse((self.dst_images / 'keypad.jpg').exists())
        self.assertIn('left out until this engine reads the keyboard: 1532022B', out.getvalue())
        self.assertNotIn('refused', out.getvalue())  # would send a mail every night
        with redirect_stdout(StringIO()):
            photo_cards.import_(self.dst_db, self.dst_images, self.archive)
        self.assertEqual(device_ids(self.dst_db), ['1532022B', '231D0129'])

    def test_import_twice_adds_nothing(self):
        self.copy()
        self.assertIn('imported 0 mappings', self.copy())
        self.assertEqual(device_ids(self.dst_db), ['231D0129'])

    def test_export_never_writes_the_source(self):
        before = self.src_db.read_bytes()
        self.run_tool('export', '--db', self.src_db, '--images', self.src_images, self.archive)
        self.assertEqual(self.src_db.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()

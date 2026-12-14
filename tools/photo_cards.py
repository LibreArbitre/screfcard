#!/usr/bin/env python3
"""Copy the published photo cards (controller mappings) from one site to another.

The photo cards are not in the repository: an admin draws them in the mapping
editor, and they live in the site's database (controller_mappings) with their
clean image in configs/controllers/. This tool copies the published ones, and
the reviewed hardware aliases of the legacy templates, between two instances
(edrefcard.info to screfcard, production to a staging...).

Standard library only, so it runs inside any container of the application:

    python photo_cards.py export --db configs/edrefcard.db --images configs/controllers cards.tar.gz
    python photo_cards.py import --db configs/edrefcard.db --images configs/controllers cards.tar.gz

export only reads (the database is opened read-only). import adds the
mappings whose device id the target does not have yet, and the images it
lacks; --replace also overwrites the mappings it already has. Drafts and
the edit history are never copied.
"""
import argparse
import io
import json
import sqlite3
import sys
import tarfile
from pathlib import Path

MAPPING_COLUMNS = ('device_id', 'device_name', 'template_name', 'image_filename', 'image_width',
                   'image_height', 'mapping_json', 'created_at', 'updated_at', 'status',
                   'updated_by', 'published_snapshot', 'has_draft')
ALIAS_COLUMNS = ('device_id', 'legacy_key', 'created_at', 'created_by')
MANIFEST = 'manifest.json'


def _images_of(row):
    """Clean image files a mapping row draws on (draft and published documents)."""
    names = set()
    if row.get('image_filename'):
        names.add(row['image_filename'])
    for document in (row.get('mapping_json'), row.get('published_snapshot')):
        try:
            data = json.loads(document or '{}')
        except ValueError:
            continue
        mapping = data.get('mapping_json', data)
        if isinstance(mapping, str):
            try:
                mapping = json.loads(mapping)
            except ValueError:
                continue
        image = mapping.get('image') if isinstance(mapping, dict) else None
        if image:
            names.add(image if image.endswith('.jpg') else f'{image}.jpg')
    return {n for n in names if '/' not in n and '\\' not in n and not n.startswith('.')}


def export(db, images, out):
    conn = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(
        'SELECT * FROM controller_mappings WHERE status = ? AND published_snapshot IS NOT NULL '
        'ORDER BY id', ('published',))]
    aliases = [dict(r) for r in conn.execute('SELECT * FROM legacy_device_aliases ORDER BY device_id')]
    conn.close()

    mappings = [{k: r.get(k) for k in MAPPING_COLUMNS} for r in rows]
    for mapping in mappings:
        mapping['has_draft'] = 0  # drafts are not copied
    wanted = sorted(set().union(*(_images_of(r) for r in rows))) if rows else []
    missing = [n for n in wanted if not (Path(images) / n).is_file()]

    manifest = {'mappings': mappings, 'aliases': [{k: a.get(k) for k in ALIAS_COLUMNS} for a in aliases],
                'images': [n for n in wanted if n not in missing]}
    with tarfile.open(out, 'w:gz') as tar:
        data = json.dumps(manifest, indent=1).encode('utf-8')
        info = tarfile.TarInfo(MANIFEST)
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
        for name in manifest['images']:
            tar.add(str(Path(images) / name), arcname=f'images/{name}')
    print(f'exported {len(mappings)} published mappings, {len(aliases)} aliases, '
          f'{len(manifest["images"])} images to {out}')
    for name in missing:
        print(f'  image not found, not exported: {name}')
    return 0


def import_(db, images, archive, replace=False):
    images = Path(images)
    images.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, 'r:gz') as tar:
        manifest = json.loads(tar.extractfile(MANIFEST).read().decode('utf-8'))
        copied_images = 0
        for name in manifest['images']:
            if '/' in name or '\\' in name or name.startswith('.'):
                continue
            target = images / name
            if target.exists():
                continue
            member = tar.getmember(f'images/{name}')
            if not member.isfile():
                continue
            target.write_bytes(tar.extractfile(member).read())
            copied_images += 1

    conn = sqlite3.connect(str(db))
    added = replaced = skipped = 0
    with conn:
        for mapping in manifest['mappings']:
            existing = conn.execute('SELECT id FROM controller_mappings WHERE UPPER(device_id) = UPPER(?)',
                                    (mapping['device_id'],)).fetchone()
            values = [mapping.get(k) for k in MAPPING_COLUMNS]
            if existing is None:
                conn.execute(f'INSERT INTO controller_mappings ({", ".join(MAPPING_COLUMNS)}) '
                             f'VALUES ({", ".join("?" * len(MAPPING_COLUMNS))})', values)
                added += 1
            elif replace:
                assignments = ', '.join(f'{k} = ?' for k in MAPPING_COLUMNS)
                conn.execute(f'UPDATE controller_mappings SET {assignments} WHERE id = ?',
                             values + [existing[0]])
                replaced += 1
            else:
                skipped += 1
        aliases = 0
        for alias in manifest['aliases']:
            cursor = conn.execute(f'INSERT OR IGNORE INTO legacy_device_aliases ({", ".join(ALIAS_COLUMNS)}) '
                                  f'VALUES ({", ".join("?" * len(ALIAS_COLUMNS))})',
                                  [alias.get(k) for k in ALIAS_COLUMNS])
            aliases += cursor.rowcount
    conn.close()
    print(f'imported {added} mappings, replaced {replaced}, kept {skipped} already present; '
          f'{aliases} aliases, {copied_images} images')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('export', 'import'):
        command = sub.add_parser(name)
        command.add_argument('--db', required=True, help='the site database (edrefcard.db)')
        command.add_argument('--images', required=True, help='configs/controllers folder')
        command.add_argument('archive', help='the .tar.gz to write or read')
        if name == 'import':
            command.add_argument('--replace', action='store_true',
                                 help='overwrite the mappings the target already has')
    args = parser.parse_args(argv)
    if args.command == 'export':
        return export(args.db, args.images, args.archive)
    return import_(args.db, args.images, args.archive, args.replace)


if __name__ == '__main__':
    sys.exit(main())

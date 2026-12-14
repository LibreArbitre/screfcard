"""Star Citizen actions found in uploaded layouts but missing from the catalogue.

A patch adds and renames actions; the cards still draw them, under a label
made from their name, in the Misc group. This report lists them with the
number of cards using each, so the catalogue can be rebuilt (or an alias
added) when it falls behind the game:

    cd /app/www && python -m sc.unknown_actions [configs folder]
"""
import sys
from collections import Counter
from pathlib import Path

from lxml import etree

from . import parser


def scan(configs):
    """Counter {action: number of layouts binding it} over the stored layouts."""
    counts = Counter()
    layouts = 0
    for path in Path(configs).glob('*/*.binds'):
        try:
            text = path.read_text('utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        if '<ActionMaps' not in text[:500]:
            continue
        try:
            document = parser.to_binds(text)
        except (etree.XMLSyntaxError, ValueError):
            continue
        layouts += 1
        counts.update(parser.unknown_actions(document))
    return counts, layouts


def main(argv):
    configs = argv[1] if len(argv) > 1 else 'configs'
    counts, layouts = scan(configs)
    print(f'{layouts} Star Citizen layouts read, {len(counts)} actions not in the catalogue')
    for action, cards in counts.most_common():
        print(f'{cards:5d}  {action}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

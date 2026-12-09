"""Import Richard's PDF; needs PyMuPDF only at build time.

Usage: python films_build/import_guide.py /path/to/guide.pdf
Never edits the hand-maintained poster metadata when rebuilding.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'data/films/films.json'


def slug(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-')


def main():
    old = {f['id']: f for f in json.loads(DEST.read_text())} if DEST.exists() else {}
    films = []
    year = None
    for page in fitz.open(sys.argv[1]):
        for block in page.get_text('dict', sort=True)['blocks']:
            if block['type'] != 0:
                continue
            lines = block['lines']
            texts = [''.join(s['text'] for s in line['spans']).strip() for line in lines]
            if len(texts) == 1 and re.fullmatch(r'(19[5-8]\d)', texts[0]):
                year = int(texts[0])
            if len(texts) < 3 or not re.match(r'\d+ min\s*\|', texts[1]):
                continue
            title = texts[0]
            runtime, genre = re.match(r'(\d+) min\s*\|\s*(.*)', texts[1]).groups()
            ident = f'{slug(title)}-{year}'
            f = dict(id=ident, title=title, year=year, runtime=int(runtime), genre=genre,
                     note=' '.join(texts[2:]), recommended=lines[0]['bbox'][0] > 70,
                     era='1955-1965' if year <= 1965 else '1966-1975' if year <= 1975 else '1976-1985')
            g = genre.lower()
            f['category'] = ('Science fiction' if any(s in g for s in ('science', 'dystopi', 'technological')) else
                             'War' if any(s in g for s in ('war', 'military')) else
                             'Thriller & mystery' if any(s in g for s in ('thriller', 'mystery', 'espionage')) else
                             'Crime' if 'crime' in g else 'Westerns' if 'western' in g else
                             'Musicals' if 'musical' in g else 'Comedy & satire' if any(s in g for s in ('comedy', 'satir')) else
                             'History & biography' if any(s in g for s in ('historical', 'biographical', 'biblical', 'medieval', 'period')) else 'Drama')
            f.update({k: v for k, v in old.get(ident, {}).items() if k not in f})
            films.append(f)
    assert len(films) == 165, len(films)
    assert len({f['id'] for f in films}) == 165
    DEST.write_text(json.dumps(films, ensure_ascii=False, indent=2) + '\n')
    print(f'Imported {len(films)} films, {sum(f["recommended"] for f in films)} recommendations.')


if __name__ == '__main__':
    main()

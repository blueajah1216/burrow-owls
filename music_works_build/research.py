"""Reproducible, polite reference collection. No network access at application runtime.

Input: Open Opus's public-domain work dump. Wikipedia text remains CC BY-SA 4.0;
revision, author-history and licence links are retained in every published entry.
Research cache is deliberately outside the repository. Stop on 403 or 429.
"""
import argparse
import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path

import requests

CACHE = Path('/private/tmp/great-works-research')
API = 'https://en.wikipedia.org/w/api.php'
UA = 'GreatGallery/1.0 (classical repertoire reference collection; https://thegreatgallery.art)'


def normal(value):
    value = value.casefold().translate(str.maketrans({'ł': 'l', 'ø': 'o', 'æ': 'ae', 'œ': 'oe', 'đ': 'd'}))
    return ''.join(c for c in unicodedata.normalize('NFKD', value)
                   if not unicodedata.combining(c))


def candidates(path):
    data = json.loads(Path(path).read_text())
    result = []
    for name, surname, birth, death, epoch, title, genre in json.loads(Path(__file__).with_name('additions.json').read_text()):
        result.append(dict(title=title, subtitle='', searchterms='', popular='1', recommended='1',
                           composer=name, surname=surname, birth=f'{birth}-01-01',
                           death=f'{death}-01-01' if death else None, epoch=epoch,
                           genre=genre, priority=6))
    for composer in data['composers']:
        for work in composer['works']:
            extra = composer['name'] in ('Bach', 'Beethoven', 'Mozart', 'Haydn', 'Schubert', 'Chopin',
                'Brahms', 'Mahler', 'Bruckner', 'Prokofiev', 'Shostakovich', 'Rachmaninoff',
                'Sibelius', 'Tchaikovsky', 'Mendelssohn', 'Dvořák', 'Nielsen') and re.match(
                r'(Symphony|String Quartet|Piano Sonata|Piano Concerto|Violin Concerto|Cello Suite|French Suite|English Suite|Goldberg)', work['title'])
            if work['recommended'] != '1' and work['popular'] != '1' and not extra:
                continue
            row = dict(work, composer=composer['complete_name'], surname=composer['name'],
                       birth=composer['birth'], death=composer['death'], epoch=composer['epoch'])
            row['priority'] = (4 if work['popular'] == '1' else 2) + (1 if composer['popular'] == '1' else 0)
            result.append(row)
    return sorted(result, key=lambda w: (-w['priority'], w['composer'], w['title']))


def search_query(work):
    title = work['title']
    # Search concise names; catalogue punctuation and keys can hide the main hit.
    title = re.sub(r',?\s+(?:op\.|BWV\.|K\.|D\.|Hob\.|RV\.|S\.|L\.|B\.)\s*\S+.*', '', title, flags=re.I)
    if re.search(r'\bno\.\s*\d+', title, re.I):
        title = re.sub(r'\s+in [A-G](?: sharp| flat)?(?: major| minor)?.*', '', title, flags=re.I)
    title = re.sub(r'\bno\.\s*', 'No. ', title, flags=re.I)
    return title.strip(' ,') + ' ' + work['composer']


def collect(work, session):
    query = work.get('query') or search_query(work)
    path = CACHE / (hashlib.sha256(('v3:' + query).encode()).hexdigest() + '.json')
    if path.exists():
        return json.loads(path.read_text())
    params = dict(action='query', format='json', formatversion=2, generator='search',
                  gsrsearch=query, gsrnamespace=0, gsrlimit=3,
                  prop='extracts|info|revisions', explaintext=1, exlimit='max', inprop='url',
                  rvprop='ids|timestamp|content', rvslots='main', exsectionformat='plain', redirects=1)
    response = session.get(API, params=params, timeout=45)
    if response.status_code in (403, 429):
        raise RuntimeError('Host blocked/throttled collection; stopping without retries.')
    response.raise_for_status()
    data = response.json()
    if 'error' in data:
        raise RuntimeError(str(data['error']))
    pages = sorted(data.get('query', {}).get('pages', []), key=lambda p: p.get('index', 99))
    path.write_text(json.dumps(dict(query=query, pages=pages), ensure_ascii=False))
    time.sleep(1.1)
    return dict(query=query, pages=pages)


def title_guesses(work):
    title = work['title'].strip()
    # Preserve an explicit disambiguation in the editorial additions.
    if title.endswith(')'):
        return [title]
    title = re.sub(r',?\s+(?:op\.|BWV\.|K\.|D\.|Hob\.|RV\.|S\.|L\.|B\.|WAB\.|FP\.|Sz\.|BB\.|H\.)\s*\S+.*', '', title, flags=re.I)
    title = re.sub(r'\bno\.\s*', 'No. ', title, flags=re.I).strip(' ,')
    if re.match(r'^(?:Piano|Violin|Cello|String|Flute|Horn|Clarinet|Oboe|Bassoon|Keyboard|Symphony|Serenade)', title):
        title = re.sub(r'\s+in [A-G](?: sharp| flat)?(?: major| minor)?.*', '', title, flags=re.I)
    title = re.sub(r'\s*[,\"]+.*', '', title).strip()
    title = title.split(':')[0]
    names = [title, re.sub(r'^\d+ ', '', title)]
    names += [n[:1].upper() + n[1:].lower() for n in names]
    if title.startswith('Sonata No.') and work['genre'] == 'Keyboard':
        names.append('Piano ' + title)
    if title.startswith('String Octet'):
        names.append(title.replace('String Octet', 'Octet'))
    return list(dict.fromkeys(n + suffix for n in names for suffix in
                             ('', ' (' + work['surname'] + ')')))


def collect_direct(works, session):
    titles = list(dict.fromkeys(t for w in works for t in title_guesses(w)))
    queried = set()
    for cached in CACHE.glob('direct-*.json'):
        previous = json.loads(cached.read_text()).get('query', {})
        queried.update(p['title'] for p in previous.get('pages', []))
        for kind in ('normalized', 'redirects'):
            queried.update(p['from'] for p in previous.get(kind, []))
    titles = [t for t in titles if t not in queried]
    print(f'{len(titles)} direct title candidates', flush=True)
    for offset in range(0, len(titles), 50):
        group = titles[offset:offset + 50]
        path = CACHE / ('direct-' + hashlib.sha256('|'.join(group).encode()).hexdigest() + '.json')
        if path.exists():
            continue
        response = session.get(API, params=dict(action='query', format='json', formatversion=2,
            titles='|'.join(group), redirects=1, prop='info|revisions', inprop='url',
            rvprop='ids|timestamp|content', rvslots='main'), timeout=90)
        if response.status_code in (403, 429):
            raise RuntimeError('Host blocked/throttled collection; stopping without retries.')
        response.raise_for_status()
        data = response.json()
        if 'error' in data:
            raise RuntimeError(str(data['error']))
        path.write_text(json.dumps(data, ensure_ascii=False))
        print(offset, sum('missing' not in p for p in data.get('query', {}).get('pages', [])), flush=True)
        time.sleep(1.1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', default='/private/tmp/great-works-openopus.json')
    parser.add_argument('--limit', type=int, default=2000)
    parser.add_argument('--direct', action='store_true')
    parser.add_argument('--composers', action='store_true')
    parser.add_argument('--titles', nargs='+', help='Collect exact article titles, including disambiguators')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers['User-Agent'] = UA
    if args.titles:
        collect_direct([dict(title=t, surname='', genre='', subtitle='') for t in args.titles], session)
        raise SystemExit
    works = candidates(args.input)
    (CACHE / 'candidates.json').write_text(json.dumps(works, ensure_ascii=False, indent=2))
    print(f'{len(works)} candidates', flush=True)
    if args.composers:
        composer_rows = [dict(title={'Rebecca Clarke': 'Rebecca Clarke (composer)'}.get(name, name), surname='', genre='', subtitle='') for name in
                         sorted({w['composer'] for w in works} - {'Anonymous'})]
        collect_direct(composer_rows, session)
        raise SystemExit
    if args.direct:
        collect_direct(works, session)
        raise SystemExit
    for index, work in enumerate(works[:args.limit]):
        result = collect(work, session)
        if index % 25 == 0:
            print(index, work['composer'], work['title'], [p['title'] for p in result['pages']], flush=True)

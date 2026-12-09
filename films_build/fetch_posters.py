"""Resolve Wikipedia film pages and cache small, credited poster images.

Build-time only; requests uses an honest UA, a per-host delay, and stops on
403/429. Metadata is preserved in films.json. No API key or runtime request.
"""
import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit
import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/films/films.json'
CACHE = Path('/private/tmp/gallery-film-wiki-cache.json')
UA = 'GreatGalleryCinema/1.0 (film poster research; https://thegreatgallery.art)'
# Explicit identities for titles also used by novels, remakes, or franchises.
OVERRIDES = {
    '8 1/2': '8½', 'Star Wars: A New Hope': 'Star Wars (film)',
    'Nineteen Eighty-Four': 'Nineteen Eighty-Four (1984 film)',
    'The Gospel According to St. Matthew': 'The Gospel According to St. Matthew (film)',
    'Fail Safe': 'Fail Safe (1964 film)', 'Playtime': 'Playtime',
}
VERIFIED = {
    'West Side Story': 'West Side Story (1961 film)',
    'The Spy Who Came in from the Cold': 'The Spy Who Came In from the Cold (film)',
    'The Shop on Main Street': 'The Shop on Main Street',
}
session = requests.Session()
session.headers['User-Agent'] = UA
last = {}


def get(url, **kw):
    host = urlsplit(url).hostname
    time.sleep(max(0, 1.2 - (time.monotonic() - last.get(host, 0))))
    response = session.get(url, timeout=30, **kw)
    last[host] = time.monotonic()
    if response.status_code in (403, 429):
        raise SystemExit(f'Stopped: {host} returned {response.status_code}; do not retry this host.')
    response.raise_for_status()
    return response


def candidates(f):
    t, y = f['title'], f['year']
    return list(dict.fromkeys([OVERRIDES.get(t, f'{t} ({y} film)'), f'{t} (film)', t]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    films = json.loads(DATA.read_text())
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    titles = list(dict.fromkeys(t for f in films for t in candidates(f) if t not in cache))
    for start in range(0, len(titles), 40):
        batch = titles[start:start + 40]
        j = get('https://en.wikipedia.org/w/api.php', params=dict(
            action='query', format='json', formatversion=2, redirects=1,
            titles='|'.join(batch), prop='pageimages|info|pageprops|extracts',
            piprop='thumbnail|name', pilicense='any', pithumbsize=300,
            inprop='url', exintro=1, explaintext=1, exchars=600, exlimit='max')).json()['query']
        aliases = {v['from']: v['to'] for kind in ('normalized', 'redirects') for v in j.get(kind, [])}
        pages = {p['title']: p for p in j['pages']}
        for title in batch:
            resolved = title
            for _ in range(5):
                resolved = aliases.get(resolved, resolved)
            cache[title] = pages.get(resolved, {})
        CACHE.write_text(json.dumps(cache, ensure_ascii=False))
        print('Resolved', min(start + 40, len(titles)), '/', len(titles), flush=True)
    missing = []
    for f in films:
        choices = [cache.get(t, {}) for t in candidates(f)]
        valid = [p for p in choices if p.get('thumbnail') and 'disambiguation' not in p.get('pageprops', {})
                 and ((re.search(r'\bfilm\b', p.get('extract', ''), re.I)
                       and str(f['year']) in p.get('extract', ''))
                      or VERIFIED.get(f['title']) == p.get('title'))]
        if f['title'] == 'The Wind and the Lion':
            file_title = 'File:Wind and the lion movie poster.jpg'
            cache_key = 'wind-poster-file'
            if cache_key not in cache:
                response = get('https://en.wikipedia.org/w/api.php', params=dict(
                    action='query', format='json', formatversion=2, titles=file_title,
                    prop='imageinfo', iiprop='url', iiurlwidth=300)).json()
                cache[cache_key] = response['query']['pages'][0]['imageinfo'][0]
                CACHE.write_text(json.dumps(cache, ensure_ascii=False))
            valid = [dict(title=f['title'], fullurl='https://en.wikipedia.org/wiki/The_Wind_and_the_Lion',
                          pageimage=file_title[5:], thumbnail={'source': cache[cache_key]['thumburl']})]
        if not valid:
            missing.append((f['title'], f['year'], [(p.get('title'), p.get('pageimage'), p.get('extract', '')[:100]) for p in choices]))
            continue
        p = valid[0]
        f.update(wiki_title=p['title'], source=p['fullurl'], poster_remote=p['thumbnail']['source'].split('?')[0],
                 poster_file=p['pageimage'], poster_source='https://en.wikipedia.org/wiki/File:' + requests.utils.quote(p['pageimage'].replace(' ', '_'), safe='()'))
        if args.download:
            dest = ROOT / 'static/films/posters' / (f['id'] + Path(unquote(urlsplit(f['poster_remote']).path)).suffix.lower())
            if not dest.exists():
                dest.write_bytes(get(f['poster_remote']).content)
            f['poster'] = 'films/posters/' + dest.name
        print(f'{f["title"]}: {p["title"]} / {p["pageimage"]}', flush=True)
    DATA.write_text(json.dumps(films, ensure_ascii=False, indent=2) + '\n')
    print('NEEDS REVIEW', json.dumps(missing, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

"""Research country/language fields from the already matched Wikipedia pages.

Build-time only. Writes a source report under /private/tmp for human review;
never replaces the reviewed catalogue values automatically. Requests are paced,
use an honest User-Agent and stop immediately on 403/429.
"""
import json
import html
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path('/private/tmp/gallery-film-metadata-revisions.json')
REPORT = Path('/private/tmp/gallery-film-origins-report.json')


def top_level_parts(text):
    """Split template arguments while preserving nested templates and links."""
    parts, start, braces, brackets, i = [], 0, 0, 0, 0
    while i < len(text):
        pair = text[i:i + 2]
        if pair == '{{':
            braces += 1
            i += 2
        elif pair == '}}':
            braces -= 1
            i += 2
        elif pair == '[[':
            brackets += 1
            i += 2
        elif pair == ']]':
            brackets -= 1
            i += 2
        else:
            if text[i] == '|' and braces == 0 and brackets == 0:
                parts.append(text[start:i])
                start = i + 1
            i += 1
    parts.append(text[start:])
    return parts


def infobox(wikitext):
    text = re.sub(r'<!--.*?-->', '', wikitext, flags=re.S)
    found = re.search(r'\{\{[Ii]nfobox[ _]film\b', text)
    if not found:
        raise ValueError('Missing film infobox')
    start, depth, i = found.start(), 0, found.start()
    while i < len(text) - 1:
        pair = text[i:i + 2]
        if pair == '{{':
            depth += 1
            i += 2
        elif pair == '}}':
            depth -= 1
            i += 2
            if depth == 0:
                fields = {}
                for arg in top_level_parts(text[start + 2:i - 2])[1:]:
                    if '=' in arg:
                        key, value = arg.split('=', 1)
                        fields[key.strip().lower()] = value.strip()
                return fields
        else:
            i += 1
    raise ValueError('Unclosed infobox')


def listed_values(text):
    """Extract infobox lists, discarding references and ancillary footnotes."""
    text = re.sub(r'<ref\b[^>]*?/\s*>', '', text, flags=re.I)
    text = re.sub(r'<ref\b[^>]*>.*?</ref>', '', text, flags=re.S | re.I)
    while '{{' in text:
        start = text.rfind('{{')
        end = text.find('}}', start)
        if end < 0:
            raise ValueError('Unclosed field template')
        parts = top_level_parts(text[start + 2:end])
        name = parts[0].strip().lower().replace('_', ' ')
        if name in ('plainlist', 'plain list', 'ubl', 'unbulleted list', 'hlist'):
            replacement = '\n'.join(parts[1:])
        else:
            replacement = ''
        text = text[:start] + replacement + text[end + 2:]
    text = re.sub(r'\[\[([^\[\]]+)\]\]', lambda m: m[1].split('|')[-1], text)
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.I)
    text = re.sub(r'<[^>]+>', '', text)
    values = [html.unescape(value.strip().lstrip('*').strip()) for value in re.split(r'\n|,', text)]
    return list(dict.fromkeys(value for value in values if value))


def main():
    films = json.loads((ROOT / 'data/films/films.json').read_text())
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    needed = [f['wiki_title'] for f in films if f['wiki_title'] not in cache]
    session = requests.Session()
    session.headers['User-Agent'] = 'GreatGalleryCinema/1.0 (film metadata research; https://thegreatgallery.art)'
    for start in range(0, len(needed), 40):
        if start:
            time.sleep(1.2)
        batch = needed[start:start + 40]
        response = session.get('https://en.wikipedia.org/w/api.php', params=dict(
            action='query', format='json', formatversion=2, titles='|'.join(batch),
            prop='revisions', rvprop='ids|content', rvslots='main', redirects=1), timeout=30)
        if response.status_code in (403, 429):
            raise SystemExit(f'Stopped on {response.status_code}; do not retry this host.')
        response.raise_for_status()
        query = response.json()['query']
        aliases = {p['from']: p['to'] for kind in ('normalized', 'redirects') for p in query.get(kind, [])}
        pages = {p['title']: p for p in query['pages']}
        for title in batch:
            resolved = title
            for _ in range(5):
                resolved = aliases.get(resolved, resolved)
            cache[title] = pages[resolved]
        CACHE.write_text(json.dumps(cache, ensure_ascii=False))
        print(f'Fetched {min(start + 40, len(needed))}/{len(needed)} film sources', flush=True)
    report = []
    for film in films:
        page = cache[film['wiki_title']]
        revision = page['revisions'][0]
        fields = infobox(revision['slots']['main']['content'])
        country = fields.get('country', fields.get('countries', ''))
        language = fields.get('language', fields.get('languages', ''))
        report.append(dict(id=film['id'], title=film['title'],
                           country_wikitext=country, language_wikitext=language,
                           countries=listed_values(country), listed_languages=listed_values(language),
                           source=f'https://en.wikipedia.org/w/index.php?oldid={revision["revid"]}'))
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    for item in report:
        print(item['title'], '|', ', '.join(item['countries']), '|', ', '.join(item['listed_languages']))
    print('Source report:', REPORT)


if __name__ == '__main__':
    main()

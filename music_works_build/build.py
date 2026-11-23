"""Build the checked-in, attributed catalogue from the local research cache.

Research-only dependency: mwparserfromhell (not needed by Flask).
Run research.py --direct first. All network activity is confined to research.py.
"""
import hashlib
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, '/private/tmp/great-works-python')
import mwparserfromhell
from research import CACHE, normal, search_query, title_guesses
from recordings import GUIDES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'music_works'
ERA_MAP = {'Medieval': 'medieval', 'Renaissance': 'renaissance', 'Baroque': 'baroque',
           'Classical': 'classical', 'Early Romantic': 'romantic', 'Romantic': 'romantic',
           'Late Romantic': 'romantic', '20th Century': 'modern', 'Post-War': 'contemporary',
           '21st Century': 'contemporary'}
ERA_NAMES = dict(medieval='Middle Ages', renaissance='Renaissance', baroque='Baroque',
                 classical='Classical', romantic='Romantic', modern='Modern', contemporary='Contemporary')
SKIP_HEADINGS = re.compile(r'^(?:notes|references|citations|sources|bibliography|further reading|external links|see also|footnotes|media|scores|editions|arrangements|adaptations|in popular culture)', re.I)
RECEPTION = re.compile(r'(?:premiere|première|performance|reception|revival|recording|discography|influence|legacy)', re.I)


def slug(value):
    return re.sub(r'[^a-z0-9]+', '-', normal(value)).strip('-')


def clean(text):
    code = mwparserfromhell.parse(text)
    for tag in list(code.filter_tags(recursive=True)):
        if str(tag.tag).lower() in ('ref', 'gallery', 'score', 'timeline', 'table', 'blockquote', 'math'):
            try:
                code.remove(tag)
            except ValueError:
                pass
    # Image captions and tables do not belong in the abridged prose reading.
    for link in list(code.filter_wikilinks(recursive=True)):
        if re.match(r'^(?:File|Image|Category):', str(link.title), re.I):
            try:
                code.remove(link)
            except ValueError:
                pass
    for template in reversed(list(code.filter_templates(recursive=True))):
        name = normal(str(template.name).strip()).replace('_', ' ')
        replacement = ''
        if name in ('lang', 'langx', 'transl', 'nowrap', 'small', 'em', 'emphasis', 'nobreak') or name.startswith('lang-'):
            positional = [str(p.value) for p in template.params if not p.showkey]
            replacement = positional[-1] if positional else ''
        elif name in ('music', 'mvar'):
            replacement = ''.join(str(p.value) for p in template.params if not p.showkey)
        elif name == 'circa':
            replacement = 'c. ' + (str(template.params[0].value) if template.params else '')
        elif name in ('start date', 'start date and age', 'date'):
            replacement = str(template.params[0].value) if template.params else ''
        elif name == 'ill' and template.params:
            replacement = str(template.params[0].value)
        try:
            code.replace(template, replacement)
        except ValueError:
            pass
    text = code.strip_code(normalize=True, collapse=True)
    text = re.sub(r'\{\|.*?\|\}', '', text, flags=re.S)
    text = re.sub(r'\[https?://[^\]]+\]', '', text)
    text = re.sub(r'\[[\d, –-]+\]', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def paragraphs(raw):
    result = []
    for line in re.split(r'\n\s*\n', raw):
        if re.match(r'^\s*(?:[|!*#;:]|\{\||==)', line):
            continue
        value = clean(line)
        # Quotations and list/table introductions can leave a dangling colon
        # after abridgement. Retain only complete preceding prose sentences.
        long_quotes = [q for q in re.findall(r'[“"]([^”"]+)[”"]', value) if len(q.split()) > 25]
        if long_quotes:
            prefix = value[:value.find(long_quotes[0]) - 1]
            boundaries = list(re.finditer(r'[.!?][”"\']?(?=\s+[A-Z])', prefix))
            value = prefix[:boundaries[-1].end()] if boundaries else ''
        if value.endswith(':'):
            boundaries = list(re.finditer(r'[.!?][”"\']?(?=\s+[A-Z])', value))
            value = value[:boundaries[-1].end()] if boundaries else ''
        if len(value.split()) < 12 or not re.search(r'[.!?][”"\']?$', value):
            continue
        if value.count('|') > 2 or '<' in value or '{{' in value or '}}' in value or '[[' in value or value.startswith(('*', '#', '|')):
            continue
        result.append(value)
    return result


def article_sections(page):
    raw = page.get('revisions', [{}])[0].get('slots', {}).get('main', {}).get('content', '')
    if re.search(r'\{\{(?:disambiguation|disambig|hndis|geodis|SIA)\b', raw, re.I):
        return [], [], raw
    code = mwparserfromhell.parse(raw)
    # Remove whole quotation blocks BEFORE splitting at blank lines. A quote
    # template can span several paragraphs, otherwise leaving unclosed markup
    # and unattributed third-party prose in the abridgement.
    for template in list(code.filter_templates(recursive=True)):
        name = normal(str(template.name).strip()).replace('_', ' ')
        if name in ('quote', 'blockquote', 'cquote', 'pull quote', 'poem quote', 'ordered list', 'plainlist'):
            try:
                code.remove(template)
            except ValueError:
                pass
    for tag in list(code.filter_tags(recursive=True)):
        if str(tag.tag).lower() in ('blockquote', 'poem'):
            try:
                code.remove(tag)
            except ValueError:
                pass
    sections, reception = [], []
    for section in code.get_sections(include_lead=True, flat=True, include_headings=True):
        headings = section.filter_headings()
        heading = clean(str(headings[0].title)) if headings else ''
        if SKIP_HEADINGS.match(heading):
            continue
        text = re.sub(r'^\s*={2,}[^\n]+={2,}\s*\n?', '', str(section))
        paras = paragraphs(text)
        if RECEPTION.search(heading):
            reception.extend(paras)
        elif paras:
            sections.append(dict(heading=heading, paragraphs=paras))
    return sections, reception, raw


def read_pages():
    aliases, pages, searches = {}, {}, {}
    for path in sorted(CACHE.glob('direct-*.json')):
        query = json.loads(path.read_text()).get('query', {})
        for kind in ('normalized', 'redirects'):
            for link in query.get(kind, []):
                aliases[normal(link['from'])] = normal(link['to'])
        for page in query.get('pages', []):
            if 'missing' not in page:
                pages[normal(page['title'])] = page
    for path in CACHE.glob('*.json'):
        if path.name == 'candidates.json' or path.name.startswith('direct-'):
            continue
        data = json.loads(path.read_text())
        if not isinstance(data, dict) or not isinstance(data.get('query'), str):
            continue
        for page in data.get('pages', []):
            if page.get('revisions', [{}])[0].get('slots'):
                pages[normal(page['title'])] = page
                searches.setdefault(data['query'], []).append(page)
    return aliases, pages, searches


def lookup(title, aliases, pages):
    key = normal(title)
    seen = set()
    while key in aliases and key not in seen:
        seen.add(key)
        key = aliases[key]
    return pages.get(key)


def category(work):
    title = normal(work['title'])
    genre = work['genre']
    if work['composer'] == 'Johann Sebastian Bach' and title.startswith('cello suites'):
        return 'Solo instrumental'
    if genre == 'Keyboard':
        return 'Solo keyboard'
    if genre == 'Vocal':
        return 'Choral & vocal'
    if genre == 'Stage':
        return 'Stage & ballet'
    if genre == 'Chamber':
        return 'Solo instrumental' if re.search(r'(?:solo|unaccompanied)', title + ' ' + normal(work['subtitle'])) else 'Chamber'
    if re.search(r'concerto|concertante|variations on a rococo|rhapsody on a theme of paganini', title):
        return 'Concertos'
    return 'Orchestra'


def source(page):
    revision = page['revisions'][0]
    return dict(title=page['title'], revision=revision['revid'], date=revision['timestamp'][:10],
                url='https://en.wikipedia.org/w/index.php?oldid=' + str(revision['revid']),
                history=page['fullurl'] + '?action=history')


def limit_paras(paras, max_words):
    result, count = [], 0
    for paragraph in paras:
        if count >= max_words:
            break
        result.append(paragraph)
        count += len(paragraph.split())
    return result


def build(draft=False):
    selection_path = Path(__file__).with_name('selection.json')
    publication_ids = None if draft else set(json.loads(selection_path.read_text()))
    aliases, pages, searches = read_pages()
    candidates = json.loads((CACHE / 'candidates.json').read_text())
    history = json.loads((ROOT / 'data/music_history/history.json').read_text())
    histories = {normal(c['name']): c for c in history['composers']}
    selected, seen, rejected, composers = [], set(), Counter(), {}
    audit = []
    for work in candidates:
        possibilities = [lookup(t, aliases, pages) for t in reversed(title_guesses(work))]
        direct_ids = {p['pageid'] for p in possibilities if p}
        possibilities += sorted(searches.get(search_query(work), []), key=lambda p: p.get('index', 99))
        chosen = None
        for page in possibilities:
            if not page or page.get('pageid') in seen:
                continue
            title = page['title']
            if work['surname'] == 'Beethoven' and re.search(r'^Symphony no\. 10\b', work['title'], re.I):
                continue
            if normal(title) in {'piano sonatas (beethoven)', 'piano concertos (mozart)', 'brandenburg concerto no. 5',
                                 'guillaume du fay', 'fanny hensel', "schubert's last sonatas", 'symphony no. 37 (mozart)'}:
                continue
            if re.match(r'^(?:List of|Category:|Template:|User:|Talk:)', title) or re.search(r'\((?:album|film|band|song|musical|soundtrack)\)', title, re.I):
                continue
            if normal(title) in {'concerto', 'fugue', 'piano sonata', 'piano quintet', 'mass',
                                 'string quartet', 'symphony', 'the mephisto waltz',
                                 '"ode-to-napoleon" hexachord', 'symphony no. 10 (beethoven)',
                                 'requiem', 'piano concerto', 'violin concerto', 'cello concerto',
                                 'piano quartet', 'string quintet', 'string sextet', 'mass (music)',
                                 'te deum', 'gloria in excelsis deo', 'piano variations'}:
                continue
            if normal(title) == normal(work['composer']) or normal(title) == normal(work['surname']):
                continue
            # Numbered sonatas/symphonies must not silently become a different number.
            requested = re.search(r'\bno\.\s*(\d+)', work['title'], re.I)
            actual = re.search(r'\bno\.\s*(\d+)', title, re.I)
            if requested and actual and requested[1] != actual[1]:
                continue
            sections, reception, raw = article_sections(page)
            if not sections:
                continue
            lead = ' '.join(sections[0]['paragraphs'])
            surname = normal(work['surname'].split(',')[0])
            if (surname not in normal(lead[:3500]) and normal(work['composer']) not in normal(lead[:3500])
                    and '(' + surname + ')' not in normal(title)):
                continue
            # Search fallback must still look like the requested work, not an artist.
            guessed = {normal(t) for t in title_guesses(work)}
            if page['pageid'] not in direct_ids and normal(title) not in guessed:
                tokens = set(re.findall(r'\w+', normal(work['title']).split(',')[0])) - {'in','a','no','major','minor','flat','sharp','the','op'}
                title_tokens = set(re.findall(r'\w+', normal(title)))
                if len(tokens & title_tokens) < min(2, len(tokens)):
                    continue
            # An individual work needs a substantial, work-specific reading.
            if sum(len(p.split()) for s in sections for p in s['paragraphs']) + sum(len(p.split()) for p in reception) < 200:
                continue
            chosen = page, sections, reception
            break
        if not chosen:
            rejected['no_substantial_match'] += 1
            continue
        page, sections, reception = chosen
        # Some articles describe the premiere in their general History section.
        # Move that prose into the performance section without repeating it.
        if not reception:
            for section_index, section in enumerate(sections):
                remaining = []
                for paragraph_index, paragraph in enumerate(section['paragraphs']):
                    if (section_index or paragraph_index) and re.search(
                            r'premier|first perform|conducted by|recorded by', paragraph, re.I):
                        reception.append(paragraph)
                    else:
                        remaining.append(paragraph)
                section['paragraphs'] = remaining
            sections = [s for s in sections if s['paragraphs']]
        seen.add(page['pageid'])
        if work['composer'] == 'Tomaso Albinoni' and page['title'] == 'Adagio in G minor':
            work = dict(work, composer='Remo Giazotto', surname='Giazotto', birth='1910-01-01',
                        death='1998-01-01', epoch='20th Century', genre='Orchestral')
        composer_id = slug(work['composer'])
        if composer_id not in composers:
            historical = histories.get(normal(work['composer']))
            birth = int(work['birth'][:4])
            death = int(work['death'][:4]) if work['death'] else None
            composers[composer_id] = dict(id=composer_id, name=work['composer'], sort_name=work['surname'],
                birth=birth, dates=f'{birth}–{death or ""}', bio=historical['bio'] if historical else '',
                history_id=historical['id'] if historical else None, source='', count=0)
            if work['composer'] == 'Anonymous':
                composers[composer_id]['birth'] = 0
                composers[composer_id]['dates'] = 'Anonymous manuscript traditions'
            elif work['surname'] == 'Pérotin':
                composers[composer_id]['dates'] = 'Active c. 1200'
            if not historical:
                bio_title = {'Rebecca Clarke': 'Rebecca Clarke (composer)'}.get(work['composer'], work['composer'])
                bio_page = lookup(bio_title, aliases, pages)
                if bio_page:
                    bio_sections, _, _ = article_sections(bio_page)
                    if bio_sections:
                        first = bio_sections[0]['paragraphs'][0]
                        sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', first)
                        composers[composer_id]['bio'] = ' '.join(sentences[:2])
                        composers[composer_id]['source'] = source(bio_page)['url']
        composer = composers[composer_id]
        composer['count'] += 1
        article_title = re.sub(r'\s+\([^)]*\)$', '', page['title'])
        # Keep the source's name for cycles, rather than mislabelling a whole set as one number.
        display_title = article_title
        work_id = slug(work['surname'] + '-' + article_title)
        if any(w['id'] == work_id for w in selected):
            work_id += '-' + str(page['pageid'])
        if publication_ids is not None and work_id not in publication_ids:
            continue
        era = ERA_MAP[work['epoch']]
        cap = 1550 if work['priority'] >= 5 else 800
        body, word_count = [], 0
        for section in sections:
            paras = limit_paras(section['paragraphs'], max(0, cap - word_count))
            if paras:
                body.append(dict(heading=section['heading'], paragraphs=paras))
                word_count += sum(len(p.split()) for p in paras)
            if word_count >= cap:
                break
        intro = body[0]['paragraphs'][0]
        teaser = ' '.join(intro.split()[:37])
        if len(intro.split()) > 37:
            teaser = teaser.rstrip('.,;:') + '…'
        subtitle = re.sub(r'^' + re.escape(display_title), '', re.sub(r'\bno\.\s*', 'No. ', work['title'], flags=re.I), flags=re.I)
        subtitle = re.sub(r'^in\s+', '', subtitle.strip(' ,'), flags=re.I)
        if subtitle == work['title'] or len(subtitle) > 100 or '(' in subtitle:
            subtitle = ''
        row = dict(id=work_id, title=display_title, subtitle=subtitle.strip(' ,'), composer=composer_id,
                   era=era, era_name=ERA_NAMES[era], category=category(work), teaser=teaser,
                   aliases=work['title'] + ' ' + work.get('searchterms', ''), priority=work['priority'])
        reception = limit_paras(reception, 700)
        word_count += sum(len(p.split()) for p in reception)
        essay = dict(sections=body, reception=reception, source=source(page),
                     interpretations=[], sound=[], interpreter_note='', word_count=word_count)
        for guide in GUIDES:
            if normal(guide['composer']) == normal(work['composer']) and re.search(guide['match'], display_title, re.I):
                if 'interpretation' in guide['roles']:
                    essay['interpretations'].append(guide['recording'])
                if 'sound' in guide['roles']:
                    essay['sound'].append(guide['recording'])
        if essay['interpretations']:
            names = list(dict.fromkeys(r['conductor'] or r['performers'] for r in essay['interpretations']))
            essay['interpreter_note'] = ('Recorded perspectives in this guide include ' + '; '.join(names) +
                '. The release notes below identify the relevant ensemble, edition and interpretive approach.')
        selected.append(row)
        audit.append(dict(id=work_id, requested=work['title'], composer=work['composer'],
                          article=page['title'], words=word_count, pageid=page['pageid']))
        (OUT / 'essays').mkdir(parents=True, exist_ok=True)
        (OUT / 'essays' / (work_id + '.json')).write_text(json.dumps(essay, ensure_ascii=False, indent=2) + '\n')
    if publication_ids is not None:
        missing = publication_ids - {w['id'] for w in selected}
        if missing:
            raise ValueError('Published selections missing from research input: ' + ', '.join(sorted(missing)))
        if not 700 <= len(selected) <= 1000:
            raise ValueError('The published catalogue must contain 700–1,000 selections')
    counts = Counter(w['composer'] for w in selected)
    composers = {cid: dict(c, count=counts[cid]) for cid, c in composers.items() if counts[cid]}
    def natural_title(title):
        return re.sub(r'\d+', lambda m: m[0].zfill(5), normal(title))
    selected.sort(key=lambda w: (normal(composers[w['composer']]['sort_name']), natural_title(w['title'])))
    data = dict(schema=1, built='2026-11-22', works=selected,
                composers=sorted(composers.values(), key=lambda c: normal(c['sort_name'])), featured=[])
    (OUT / 'index.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    (CACHE / 'audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))
    print('Selected:', len(selected), 'composers:', len(composers), 'rejected:', dict(rejected))
    print('Eras:', dict(Counter(w['era'] for w in selected)))
    print('Words:', sum(a['words'] for a in audit), 'minimum:', min(a['words'] for a in audit))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--draft', action='store_true', help='Build the uncurated research pool, never publish it')
    build(draft=parser.parse_args().draft)

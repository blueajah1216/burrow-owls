"""Great Works: file-backed repertoire, independent of concert scraping and SQL.

Only the small index is loaded to browse; long essays are read on their own pages.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

from flask import abort, render_template, request, url_for

from music_history import search_text

ROOT = Path(__file__).parent / 'data' / 'music_works'
PAGE_SIZE = 30
ERAS = [
    ('medieval', 'Middle Ages', 'Before 1400'),
    ('renaissance', 'Renaissance', 'c. 1400–1600'),
    ('baroque', 'Baroque', 'c. 1600–1750'),
    ('classical', 'Classical', 'c. 1750–1820'),
    ('romantic', 'Romantic', 'The long nineteenth century'),
    ('modern', 'Modern', 'Twentieth-century transformations'),
    ('contemporary', 'Contemporary', 'Post-war to the present'),
]
CATEGORIES = ['Orchestra', 'Concertos', 'Chamber', 'Solo keyboard', 'Solo instrumental', 'Choral & vocal', 'Stage & ballet']


@lru_cache(maxsize=1)
def load_works():
    data = json.loads((ROOT / 'index.json').read_text())
    data['by_id'] = {w['id']: w for w in data['works']}
    data['composer_by_id'] = {c['id']: c for c in data['composers']}
    for work in data['works']:
        composer = data['composer_by_id'][work['composer']]
        work['search'] = search_text(' '.join((work['title'], work.get('subtitle', ''),
            composer['name'], work['category'], work.get('aliases', ''))))
    return data


@lru_cache(maxsize=24)
def load_work(slug):
    return json.loads((ROOT / 'essays' / (slug + '.json')).read_text())


def register_works_routes(bp):
    @bp.get('/great-works', strict_slashes=False)
    def great_works():
        data = load_works()
        query = request.args.get('q', '').strip()[:150]
        era = request.args.get('era', '')
        if era not in dict((e[0], e[1]) for e in ERAS):
            era = ''
        category = request.args.get('type', '')
        if category not in CATEGORIES:
            category = ''
        composer_id = request.args.get('composer', '')
        if composer_id not in data['composer_by_id']:
            composer_id = ''
        sort = request.args.get('sort', 'composer')
        if sort not in ('composer', 'title', 'period'):
            sort = 'composer'
        tokens = search_text(query).split()
        matches = [w for w in data['works'] if (not era or era == w['era'])
                   and (not category or category == w['category'])
                   and (not composer_id or composer_id == w['composer'])
                   and all(t in w['search'] for t in tokens)]
        if sort == 'title':
            matches.sort(key=lambda w: search_text(w['title']))
        elif sort == 'period':
            era_order = {e[0]: i for i, e in enumerate(ERAS)}
            matches.sort(key=lambda w: (era_order[w['era']], data['composer_by_id'][w['composer']]['birth'], w['title']))
        pages = max(1, math.ceil(len(matches) / PAGE_SIZE))
        page = request.args.get('page', 1, type=int) or 1
        page = min(pages, max(1, page))
        filters = dict(q=query, era=era, type=category, composer=composer_id, sort=sort)

        def page_url(number):
            return url_for('music.great_works', **{k: v for k, v in filters.items() if v}, page=number) + '#catalogue'

        return render_template('music_works/index.html', data=data, works=matches[(page - 1) * PAGE_SIZE:page * PAGE_SIZE],
            composers=data['composer_by_id'], era_options=ERAS, categories=CATEGORIES, query=query,
            selected_era=era, selected_type=category, selected_composer=composer_id,
            selected_sort=sort, total=len(matches), page=page, pages=pages, page_url=page_url,
            start=(page - 1) * PAGE_SIZE + 1 if matches else 0, end=min(page * PAGE_SIZE, len(matches)),
            featured=[data['by_id'][s] for s in data.get('featured', []) if s in data['by_id']],
            filtered=bool(query or era or category or composer_id))

    @bp.get('/great-works/<slug>')
    def great_work(slug):
        data = load_works()
        work = data['by_id'].get(slug)
        if work is None:
            abort(404)
        essay = load_work(slug)
        composer = data['composer_by_id'][work['composer']]
        related = [w for w in data['works'] if w['composer'] == work['composer'] and w['id'] != slug][:6]
        return render_template('music_works/work.html', work=work, essay=essay, composer=composer,
                               era=dict((e[0], e[1]) for e in ERAS)[work['era']], related=related,
                               composers=data['composer_by_id'])

    @bp.get('/great-works/about')
    def great_works_about():
        return render_template('music_works/about.html', data=load_works())

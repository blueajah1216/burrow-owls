"""The film library and Richard's personal cinema guide on The Great Gallery."""
import json
import math
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path

from flask import Blueprint, abort, redirect, render_template, request, url_for

bp = Blueprint("films", __name__)

ERAS = [
    {"id": "1955-1965", "years": "1955–1965", "name": "Civilization, conscience & history"},
    {"id": "1966-1975", "years": "1966–1975", "name": "Revolution, power & disillusionment"},
    {"id": "1976-1985", "years": "1976–1985", "name": "Identity, technology & the individual"},
]


@lru_cache(maxsize=1)
def load_films():
    return json.loads((Path(__file__).parent / "data/films/films.json").read_text(encoding="utf-8"))


def init_films(app):
    app.register_blueprint(bp)


@bp.route("/films", strict_slashes=False)
def legacy():
    query = request.query_string.decode('utf-8', errors='replace')
    return redirect(url_for('films.richard') + ('?' + query if query else ''), code=301)


@bp.route("/film/richard", strict_slashes=False)
def richard():
    library = load_library()
    films = [dict(film, gallery_id=library['by_richard'][film['id']]['id']) for film in load_films()]
    by_id = {f["id"]: f for f in films}
    return render_template(
        "films/index.html", films=films, eras=ERAS,
        years=sorted({f["year"] for f in films}),
        categories=sorted({f["category"] for f in films}),
        featured=[by_id[key] for key in ("vertigo-1958", "2001-a-space-odyssey-1968", "amadeus-1984")],
    )


def search_text(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold()) if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def load_library():
    data = json.loads((Path(__file__).parent / 'data/films/library.json').read_text(encoding='utf-8'))
    for film in data['films']:
        film['search'] = search_text(' '.join([film['title'], film['original_title'], str(film['year']),
            *film['genres'], *film['languages'], *film['countries'],
            *[a['recipient'] for a in film['awards']]]))
    data['by_id'] = {film['id']: film for film in data['films']}
    data['by_richard'] = {film['richard_id']: film for film in data['films'] if film.get('richard_id')}
    return data


def integer_arg(name, low, high):
    try:
        value = int(request.args.get(name, ''))
    except (TypeError, ValueError):
        return None
    return min(max(value, low), high)


@bp.route('/film', strict_slashes=False)
@bp.route('/film/p/<film_id>')
def index(film_id=None):
    data = load_library()
    selected_film = data['by_id'].get(film_id) if film_id else None
    if film_id and not selected_film:
        abort(404)
    films = [selected_film] if selected_film else data['films']
    latest = data['awards_through']
    current_year = date.today().year
    options = {
        'genres': sorted({g for f in data['films'] for g in f['genres']}),
        'languages': sorted({l for f in data['films'] for l in f['languages']}),
        'awards': data['award_categories'],
    }
    allowed_awards = {a['id'] for a in options['awards']} | {'any'}
    q = request.args.get('q', '').strip()[:150]
    genre = request.args.get('genre', '')
    language = request.args.get('language', '')
    award = request.args.get('award', '')
    sort = request.args.get('sort', 'selection')
    genre = genre if genre in options['genres'] else ''
    language = language if language in options['languages'] else ''
    award = award if award in allowed_awards else ''
    sort = sort if sort in ('selection','newest','oldest','title','rating','oscars','award-year') else 'selection'
    start = integer_arg('from', 1930, current_year)
    end = integer_arg('to', 1930, current_year)
    award_from = integer_arg('award_from', 1930, latest)
    award_to = integer_arg('award_to', 1930, latest)
    if request.args.get('period') == 'fifty':
        award_from, award_to = latest - 49, latest
        if sort == 'selection':
            sort = 'award-year'
    if start and end and start > end:
        start, end = end, start
    if award_from and award_to and award_from > award_to:
        award_from, award_to = award_to, award_from
    # Entering ceremony years means a winner search even without a category.
    if (award_from or award_to) and not award:
        award = 'any'
    score = integer_arg('score', 0, 10) or 0
    filters = {'q':q,'genre':genre,'language':language,'award':award,'sort':sort,
               'from':start,'to':end,'award_from':award_from,'award_to':award_to,'score':score}
    terms = search_text(q).split()
    shown = []
    for film in films:
        if not all(t in film['search'] for t in terms): continue
        if genre and genre not in film['genres']: continue
        if language and language not in film['languages']: continue
        if start and film['year'] < start: continue
        if end and film['year'] > end: continue
        if score and (film['rating'] is None or film['rating'] < score): continue
        wins = [a for a in film['awards'] if (not award or award == 'any' or a['category'] == award)
                and (not award_from or a['year'] >= award_from) and (not award_to or a['year'] <= award_to)]
        if award and not wins: continue
        # Request-specific display data must not mutate the cached catalogue.
        shown.append(dict(film, matching_awards=wins))
    key = {
        'selection': lambda f:(f['rank'],),
        'newest': lambda f:(-f['year'], f['rank']),
        'oldest': lambda f:(f['year'], f['rank']),
        'title': lambda f:(search_text(f['title']), f['year']),
        'rating': lambda f:(-(f['rating'] or 0), -f['votes'], f['rank']),
        'oscars': lambda f:(-len(f['awards']), f['rank']),
        'award-year': lambda f:(-max((a['year'] for a in f['matching_awards']), default=0), f['rank']),
    }[sort]
    shown.sort(key=key)
    total = len(shown)
    pages = max(1, math.ceil(total / 36))
    page = min(integer_arg('page', 1, pages) or 1, pages)
    def page_url(number):
        return url_for('films.index', **{k:v for k,v in filters.items() if v not in ('',None,0)}, page=number) + '#library'
    return render_template('films/library.html', data=data, films=shown[(page-1)*36:page*36],
        options=options, filters=filters, total=total, page=page, pages=pages,
        start=(page-1)*36+1 if total else 0, end=min(page*36,total), page_url=page_url,
        filtered=bool(film_id) or any(v not in ('',None,0,'selection') for v in filters.values()),
        selected_film=selected_film,
        latest=latest, first_fifty=latest-49, current_year=current_year,
        award_name=next((a['name'] for a in options['awards'] if a['id']==award), 'Oscar'),
        decade_counts={d:sum(d<=f['year']<d+10 for f in data['films']) for d in range(1930,current_year+1,10)})


@bp.route('/film/selection')
def selection():
    return render_template('films/selection.html', data=load_library())

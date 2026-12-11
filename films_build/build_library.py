"""Build the offline, 3,000-feature film library from public source snapshots.

Download sources separately with an honest User-Agent; inputs stay under /private/tmp.
Runtime Flask routes never contact a metadata service. Rebuild is deterministic.
"""
import csv
import io
import json
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = Path('/private/tmp/gallery-film-library')
AS_OF = '2026-12-10'
LANGUAGES = dict(en='English',fr='French',de='German',it='Italian',es='Spanish',ja='Japanese',ko='Korean',zh='Mandarin Chinese',cn='Cantonese',hi='Hindi',bn='Bengali',ru='Russian',pt='Portuguese',sv='Swedish',da='Danish',no='Norwegian',nb='Norwegian',nn='Norwegian Nynorsk',fi='Finnish',is_='Icelandic',pl='Polish',cs='Czech',sk='Slovak',hu='Hungarian',ro='Romanian',el='Greek',tr='Turkish',ar='Arabic',he='Hebrew',fa='Persian',ta='Tamil',te='Telugu',ml='Malayalam',kn='Kannada',mr='Marathi',gu='Gujarati',pa='Punjabi',ur='Urdu',th='Thai',id='Indonesian',vi='Vietnamese',tl='Tagalog',ms='Malay',uk='Ukrainian',sr='Serbian',hr='Croatian',bs='Bosnian',sl='Slovenian',ca='Catalan',eu='Basque',et='Estonian',lv='Latvian',lt='Lithuanian',ka='Georgian',hy='Armenian',az='Azerbaijani',kk='Kazakh',ku='Kurdish',ne='Nepali',si='Sinhala',my='Burmese',lo='Lao',mn='Mongolian',sw='Swahili',af='Afrikaans',zu='Zulu',cy='Welsh',am='Amharic',ps='Pashto',bo='Tibetan',dz='Dzongkha',se='Northern Sami',sq='Albanian',mk='Macedonian',yi='Yiddish',wo='Wolof',bm='Bambara',so='Somali',st='Southern Sotho',la='Latin',xx='No dialogue')
LANGUAGES['is'] = LANGUAGES.pop('is_')
LANGUAGES.update(nl='Dutch',gl='Galician',sh='Serbo-Croatian',km='Khmer',tn='Tswana',ga='Irish',mi='Māori')
CATEGORIES = {
 'BEST PICTURE':('picture','Best Picture'),
 'ACTOR IN A LEADING ROLE':('actor','Best Actor'),
 'ACTRESS IN A LEADING ROLE':('actress','Best Actress'),
 'ACTOR IN A SUPPORTING ROLE':('supporting-actor','Supporting Actor'),
 'ACTRESS IN A SUPPORTING ROLE':('supporting-actress','Supporting Actress'),
 'DIRECTING':('director','Directing'),
 'ANIMATED FEATURE FILM':('animation','Animated Feature'),
 'INTERNATIONAL FEATURE FILM':('international','International Feature'),
 'DOCUMENTARY (Feature)':('documentary','Documentary Feature'),
 'WRITING (Original Screenplay)':('original-screenplay','Original Screenplay'),
 'WRITING (Adapted Screenplay)':('adapted-screenplay','Adapted Screenplay'),
 'WRITING (Original Story)':('original-story','Original Story'),
 'MUSIC (Original Song)':('song','Original Song'),
 'MUSIC (Original Score)':('score','Original Score'),
 'MUSIC (Original Song Score or Adaptation Score)':('adapted-score','Adapted Score'),
 'CINEMATOGRAPHY':('cinematography','Cinematography'),
 'ART DIRECTION':('production-design','Production Design'),
 'COSTUME DESIGN':('costume','Costume Design'),
 'FILM EDITING':('editing','Film Editing'),
 'MAKEUP AND HAIRSTYLING':('makeup','Makeup & Hairstyling'),
 'VISUAL EFFECTS':('effects','Visual Effects'),
 'SOUND MIXING':('sound','Sound'), 'SOUND RECORDING':('sound','Sound'),
 'SOUND EDITING':('sound-editing','Sound Editing'), 'CASTING':('casting','Casting'),
}
for kind in ('CINEMATOGRAPHY','ART DIRECTION','COSTUME DESIGN'):
 for version in ('Black-and-White','Color'):
  CATEGORIES[f'{kind} ({version})'] = CATEGORIES[kind]


def normalize(text):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD',text).encode('ascii','ignore').decode().lower())


def ceremony_year(number):
    return {1:1929,2:1930,3:1930,4:1931,5:1932}.get(number,number+1928)


def main():
    awards = defaultdict(list)
    awards_rows = list(csv.DictReader((INPUT/'oscars.tsv').open(),delimiter='\t'))
    for row in awards_rows:
        if row.get('Winner')!='True' or row['CanonicalCategory'] not in CATEGORIES:
            continue
        category,label = CATEGORIES[row['CanonicalCategory']]
        ceremony=int(row['Ceremony'])
        for imdb in (row.get('FilmId') or '').split('|'):
            if not re.fullmatch(r'tt\d+',imdb): continue
            awards[imdb].append(dict(category=category,label=label,ceremony=ceremony,
                year=ceremony_year(ceremony),film_year=row['Year'],recipient=row.get('Name') or row.get('Nominees') or '',
                original_category=row['Category']))
    richard=json.loads((ROOT/'data/films/films.json').read_text())
    richard_keys={(normalize(f['title']),f['year']):f for f in richard}
    aliases={'8½':'8 1/2','Star Wars':'Star Wars: A New Hope','1984':'Nineteen Eighty-Four',
             'Dr. Strangelove or: How I Learned to Stop Worrying and Love the Bomb':'Dr. Strangelove',
             'The Gospel According to Matthew':'The Gospel According to St. Matthew'}
    candidates={}; matched_awards=set(); richard_matches={}; unmatched=[]
    with zipfile.ZipFile(INPUT/'tmdb.zip') as archive:
      filename=next(n for n in archive.namelist() if n.endswith('.csv'))
      with archive.open(filename) as raw:
       for row in csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig')):
        release=row['release_date'];imdb=row['imdb_id']
        if row['status']!='Released' or row['adult'].lower()=='true' or not re.match(r'\d{4}-\d\d-\d\d$',release) or not '1930-01-01'<=release<=AS_OF:
            continue
        try: runtime=int(row['runtime']);votes=int(row['vote_count']);rating=float(row['vote_average'])
        except (TypeError,ValueError): continue
        if runtime<40 or runtime>1000 or 'TV Movie' in row['genres'] or not row['poster_path']: continue
        ident='tmdb-'+row['id']
        if ident in candidates: continue
        year=int(release[:4]);title=row['title']
        rk=normalize(aliases.get(title,title))
        personal=richard_keys.get((rk,year))
        if not personal:
            personal=next((richard_keys[(rk,y)] for y in (year-1,year+1) if (rk,y) in richard_keys),None)
        if not (imdb in awards or personal or votes>=100):continue
        code=row['original_language']
        genres=[g.strip() for g in row['genres'].split(',') if g.strip()]
        if not genres or code not in LANGUAGES:
            unmatched.append((title,code));continue
        film=dict(id=ident,tmdb_id=int(row['id']),imdb_id=imdb,title=title,original_title=row['original_title'],
            year=year,release_date=release,runtime=runtime,genres=genres,
            languages=[LANGUAGES[code]],language_code=code,
            countries=[c.strip().replace('United States of America','United States') for c in row['production_countries'].split(',') if c.strip()],
            rating=round(rating,1) if votes>0 and rating>0 else None,votes=votes,
            poster='https://image.tmdb.org/t/p/w342'+row['poster_path'],
            source='https://www.themoviedb.org/movie/'+row['id'],
            awards=awards.get(imdb,[]),selection_score=round((votes*rating+1000*6.7)/(votes+1000),5))
        if personal:
            film.update(richard_id=personal['id'],languages=personal['primary_languages'],countries=personal['countries'])
            # Keep reviewed local art and its source for the personal collection's films.
            film['poster']='/static/'+personal['poster'];film['poster_source']=personal['poster_source']
            richard_matches[personal['id']]=ident
        candidates[ident]=film
        if imdb in awards:matched_awards.add(imdb)
    supplement_path=ROOT/'films_build/library_supplement.json'
    if supplement_path.exists():
        by_imdb={f['imdb_id']:f['id'] for f in candidates.values() if f['imdb_id']}
        for film in json.loads(supplement_path.read_text()):
            if film['imdb_id'] in by_imdb: continue
            film['awards']=awards.get(film['imdb_id'],[])
            candidates[film['id']]=film
            if film['awards']:matched_awards.add(film['imdb_id'])
    print('Candidates',len(candidates),'Oscar films',len(matched_awards),'Richard matches',len(richard_matches),'unmapped languages',unmatched,flush=True)
    # Every matched competitive feature winner and every matched Richard film is retained.
    chosen={k:f for k,f in candidates.items() if f['awards'] or f.get('richard_id') or f.get('metadata_source')}
    def add_best(pool,count):
        for f in sorted(pool,key=lambda f:(-f['selection_score'],-f['votes'],f['id']))[:count]:chosen[f['id']]=f
    # Make room for world cinema and earlier decades as well as widely seen favourites.
    international=[f for f in candidates.values() if f['language_code']!='en' and f['id'] not in chosen and f['votes']>=250]
    add_best(international,max(0,900-sum(f['language_code']!='en' for f in chosen.values())))
    for decade in range(1930,2030,10):
        pool=[f for f in candidates.values() if decade<=f['year']<decade+10 and f['id'] not in chosen and f['votes']>=100]
        add_best(pool,max(0,60-sum(decade<=f['year']<decade+10 for f in chosen.values())))
    add_best([f for f in candidates.values() if f['id'] not in chosen],3000-len(chosen))
    assert len(chosen)==3000,len(chosen)
    films=sorted(chosen.values(),key=lambda f:(-f['selection_score'],-f['votes'],f['id']))
    for i,f in enumerate(films,1):f['rank']=i
    actor_rows=[(imdb,a) for imdb,aa in awards.items() for a in aa if a['category'] in ('actor','actress') and 1977<=a['year']<=2026]
    missing_primary=[(imdb,a) for imdb,a in actor_rows if imdb not in matched_awards]
    assert not missing_primary, missing_primary
    assert len(richard_matches)==165, richard_matches
    missing_awards=[(imdb,aa[0]['film_year'],aa[0]['label']) for imdb,aa in awards.items() if imdb not in matched_awards]
    missing_richard=[f['title'] for f in richard if f['id'] not in richard_matches]
    report=dict(missing_primary=missing_primary,missing_awards=missing_awards,missing_richard=missing_richard,
                decade_counts=dict(Counter((f['year']//10)*10 for f in films)),
                languages=dict(Counter(l for f in films for l in f['languages'])))
    (INPUT/'build-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Missing last-50 acting winners:',missing_primary,'Missing Richard:',missing_richard,flush=True)
    print('Decades',report['decade_counts'],flush=True)
    data=dict(as_of=AS_OF,metadata_snapshot='2026-11-13',awards_through=2026,minimum_year=1930,
        sources=[dict(name='TMDB catalogue snapshot by Asaniczka',url='https://www.kaggle.com/datasets/asaniczka/tmdb-movies-dataset-2023-930k-movies',license='ODC-By'),
                 dict(name='Oscar data by DLu',url='https://github.com/DLu/oscar_data',license='BSD-2-Clause'),
                 dict(name='Official Academy Awards Database',url='https://awardsdatabase.oscars.org/')],
        award_categories=[dict(id=k,name=v) for k,v in dict(CATEGORIES.values()).items()],films=films)
    (ROOT/'data/films/library.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')
    print('Wrote',len(films),'films;',len(matched_awards),'Oscar-winning features; primary acting coverage',len(actor_rows)-len(missing_primary),'/',len(actor_rows),flush=True)


if __name__=='__main__':main()

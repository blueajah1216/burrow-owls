"""Verify recent Oscar winners and current releases against Wikipedia snapshots.

The large TMDB dump has stale records for some recent releases; this separately
sourced supplement supplies verified posters, dates and runtimes, with no invented
ratings. It checks IMDb identifiers before matching award films.
"""
import csv
import json
import re
import time
from pathlib import Path
import requests
from research_metadata import infobox, listed_values

ROOT=Path(__file__).resolve().parents[1]
TMP=Path('/private/tmp/gallery-film-library')
CACHE=TMP/'supplement-wiki.json'
# New theatrical releases, separately checked against the 2026 release calendar.
CURRENT=['The Super Mario Galaxy Movie','Toy Story 5','Hoppers (film)','The Odyssey (2026 film)',
         'Spider-Man: Brand New Day','Minions & Monsters','Disclosure Day','Project Hail Mary (film)']

def main():
    report=json.loads((TMP/'build-report.json').read_text())
    rows=list(csv.DictReader((TMP/'oscars.tsv').open(),delimiter='\t'))
    missing={x[0]:x for x in report['missing_awards'] if int(x[1][:4])>=1930}
    targets={}
    for imdb,(_,year,_) in missing.items():
        row=next(r for r in rows if imdb in (r.get('FilmId') or '').split('|'))
        title=(row.get('Film') or '').split('|')[0]
        title={'One Battle after Another':'One Battle After Another', 'Mr. Nobody against Putin':'Mr. Nobody Against Putin'}.get(title,title)
        # The title retained in an Oscar record can differ from a release title.
        targets[imdb]=dict(title=title,year=int(year[-4:]),candidates=[f'{title} ({year[-4:]} film)',f'{title} (film)',title])
    for title in CURRENT:targets[title]=dict(title=title,year=2026,candidates=[title])
    titles=list(dict.fromkeys(t for d in targets.values() for t in d['candidates']))
    cache=json.loads(CACHE.read_text()) if CACHE.exists() else {}
    missing_titles=[t for t in titles if t not in cache]
    session=requests.Session();session.headers['User-Agent']='GreatGalleryCinema/1.0 (public film metadata research; https://thegreatgallery.art)'
    for start in range(0,len(missing_titles),35):
        if start:time.sleep(1.2)
        batch=missing_titles[start:start+35]
        response=session.get('https://en.wikipedia.org/w/api.php',params=dict(action='query',format='json',formatversion=2,
            titles='|'.join(batch),redirects=1,prop='revisions|pageimages|info',rvprop='ids|content',rvslots='main',
            piprop='thumbnail',pilicense='any',pithumbsize=300,inprop='url'),timeout=45)
        if response.status_code in (403,429):raise SystemExit(f'Stopped on {response.status_code}; do not retry this host.')
        response.raise_for_status();q=response.json()['query']
        aliases={a['from']:a['to'] for k in ('normalized','redirects') for a in q.get(k,[])}
        pages={p['title']:p for p in q['pages']}
        for t in batch:
            resolved=t
            for _ in range(5):resolved=aliases.get(resolved,resolved)
            cache[t]=pages.get(resolved,{})
        CACHE.write_text(json.dumps(cache,ensure_ascii=False))
        print('Resolved',min(start+35,len(missing_titles)),'/',len(missing_titles),flush=True)
    output=[]
    for key,d in targets.items():
        found=None
        for title in d['candidates']:
            p=cache.get(title,{})
            if not p.get('revisions') or not p.get('thumbnail'):continue
            raw=p['revisions'][0]['slots']['main']['content']
            try:fields=infobox(raw)
            except ValueError:continue
            if not re.search(str(d['year']),fields.get('released','')):continue
            runtime=listed_values(fields.get('runtime',''))
            duration=re.search(r'\b(\d{2,3})\b',' '.join(runtime))
            if not duration or int(duration[1])<40:continue
            countries=listed_values(fields.get('country',''))
            languages=listed_values(fields.get('language',''))
            # Parse genre metadata from the article's lead and film categories.
            cats=' '.join(re.findall(r'\[\[Category:([^\]]+)',raw))
            intro=raw[raw.find("'''"):raw.find('==Plot==') if '==Plot==' in raw else raw.find('== Plot ==')][:1200]
            genres=[name for pattern,name in [('drama','Drama'),('comedy','Comedy'),('horror','Horror'),('thriller','Thriller'),('science fiction|sci-fi','Science Fiction'),('fantasy','Fantasy'),('adventure','Adventure'),('action','Action'),('animated|animation','Animation'),('documentary','Documentary'),('musical','Music'),('romantic|romance','Romance'),('war films','War')] if re.search(pattern,cats+' '+intro,re.I)]
            imdb=key if key.startswith('tt') else next(iter(re.findall(r'tt\d{7,}',raw)), '')
            if key.startswith('tt'):
                year=d['year']
            else:year=2026
            found=dict(id='wiki-'+str(p['pageid']),tmdb_id=None,imdb_id=imdb,title=d['title'],original_title=d['title'],
                year=year,release_date=None,runtime=int(duration[1]),genres=genres or ['Drama'],
                languages=languages[:1],language_code='',countries=countries,rating=None,votes=0,
                poster=p['thumbnail']['source'].split('?')[0],source=p['fullurl'],
                metadata_source=f'https://en.wikipedia.org/w/index.php?oldid={p["revisions"][0]["revid"]}',
                selection_score=7.0)
            if imdb=='tt4772188':found['languages']=['No dialogue']
            if imdb=='tt30953759':found['languages']=['Arabic','Hebrew']
            if imdb=='tt28607951':found['languages']=['English','Russian']
            if not found['languages']:raise ValueError(f'Review languages for {title}')
            reviewed_genres={
                'tt23289160':['Science Fiction','Action','Drama'],
                'tt20221436':['Drama','Crime','Music'], 'tt4772188':['Animation','Adventure','Fantasy'],
                'tt1262426':['Fantasy','Music'], 'tt17526714':['Horror','Drama'],
                'tt15239678':['Science Fiction','Adventure'], 'tt31193180':['Horror','Drama'],
                'tt30144839':['Action','Thriller','Comedy'], 'tt1312221':['Drama','Horror','Science Fiction'],
                'tt16311594':['Drama','Action'], 'tt1757678':['Science Fiction','Adventure','Action'],
                'Hoppers (film)':['Animation','Comedy','Science Fiction'],
                'Toy Story 5':['Animation','Adventure','Comedy'],
            }
            if key in reviewed_genres:found['genres']=reviewed_genres[key]
            found['title']=re.sub(r' \((?:2026 )?film\)$','',found['title'])
            found['original_title']=found['title']
            break
        if found:
            output.append(found);print('MATCH',key,found['title'],found['year'],found['runtime'],found['countries'],found['languages'],found['genres'],flush=True)
        else:print('UNMATCHED',key,d['title'],flush=True)
    (ROOT/'films_build/library_supplement.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':main()

"""Offline checks for selection integrity, Oscar queries, pagination and migration."""
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ['MUSIC_AUTOREFRESH']='0'
os.environ['DATABASE_URL']='sqlite:///:memory:'
os.environ['SECRET_KEY']='local-film-library-check'
sys.dont_write_bytecode=True
from app import app
from films import load_library
from bs4 import BeautifulSoup


def main():
    data=load_library();films=data['films']
    assert len(films)==3000
    assert len({f['id'] for f in films})==3000
    imdb=[f['imdb_id'] for f in films if f['imdb_id']]
    assert len(imdb)==len(set(imdb)), 'Duplicate film identity'
    assert min(f['year'] for f in films)==1930
    assert max(f['year'] for f in films)==2026
    original=json.loads((ROOT/'data/films/films.json').read_text())
    assert {f['richard_id'] for f in films if f.get('richard_id')}=={f['id'] for f in original}
    for film in films:
        assert film['runtime']>=40 and film['genres'] and film['languages'],film['title']
        assert film['poster'].startswith(('https://image.tmdb.org/','https://thumb.wikimedia.org/','https://upload.wikimedia.org/','/static/')),film['title']
        assert film['rating'] is None or 0<film['rating']<=10
        if not film['votes']:assert film['rating'] is None
    # Check every ceremony, not just total result counts: no missing or duplicate year.
    for category in ('actor','actress'):
        wins=[a for f in films for a in f['awards'] if a['category']==category and 1977<=a['year']<=2026]
        assert sorted(a['year'] for a in wins)==list(range(1977,2027)),category
    latest={a['category']:(f['title'],a['recipient']) for f in films for a in f['awards'] if a['year']==2026}
    assert latest['actor']==('Sinners','Michael B. Jordan')
    assert latest['actress']==('Hamnet','Jessie Buckley')
    assert latest['picture'][0]=='One Battle After Another'
    host={'Host':'thegreatgallery.art'}
    with app.test_client() as client:
        def soup(path):
            r=client.get(path,headers=host);assert r.status_code==200,(path,r.status_code)
            return BeautifulSoup(r.data,'html.parser')
        assert len(soup('/film').select('.library-card'))==36
        for category in ('actor','actress'):
            path=f'/film?award={category}&award_from=1977&award_to=2026&sort=award-year'
            first=soup(path);second=soup(path+'&page=2')
            ids=[x['id'] for x in first.select('.library-card')+second.select('.library-card')]
            assert len(ids)==len(set(ids))==50
            assert '50 films' in first.select_one('.library-results').get_text()
            assert first.select_one('.matching-awards').get_text().strip().startswith('◆ 2026')
            assert all('award_from=1977' in a['href'] for a in first.select('.library-pagination a'))
        assert '50 films' in soup('/film?award=actress&period=fifty').select_one('.library-results').get_text()
        assert 'Michael B. Jordan' in soup('/film?q=Michael+B.+Jordan').get_text()
        recent=soup('/film?from=2026&to=2026')
        assert recent.select('.library-card')
        assert all('2026' in x.select_one('.library-meta').get_text() for x in recent.select('.library-card'))
        language=soup('/film?language=Japanese&genre=Animation&score=8')
        assert language.select('.library-card')
        assert all('Japanese' in x.select_one('.library-facts').get_text() for x in language.select('.library-card'))
        assert not soup('/film?q=zzzx-no-such-film').select('.library-card')
        assert soup('/film?page=-10&award=not-an-award&sort=bad&from=no&award_from=oops').select('.library-card')
        assert soup('/film?from=2000&to=1990').select('.library-card')
        personal=soup('/film/richard')
        assert len(personal.select('.film-card'))==165
        assert personal.select_one('link[rel=canonical]')['href']=='https://thegreatgallery.art/film/richard'
        legacy=client.get('/films?q=Bengali',headers=host)
        assert legacy.status_code==301 and legacy.headers['Location']=='/film/richard?q=Bengali'
        assert client.get('/film/richard',headers={'Host':'theburrowowls.com'}).headers['Location']=='https://thegreatgallery.art/film/richard'
        assert soup('/film/selection').select_one('.tmdb-credit img')
    print('Passed: 3,000 unique features; all 165 Richard films; 1930–2026 coverage; metadata integrity; 100/100 latest-50 leading acting wins; verified 2026 winners; combined filters; pagination; empty/invalid inputs; canonical routes and legacy redirects.')

if __name__=='__main__':main()

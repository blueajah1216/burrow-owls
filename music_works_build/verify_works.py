"""Offline content, Gallery-host routing, query isolation and saved-work checks."""
import json
import os
import re
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

os.environ.update(DATABASE_URL='sqlite:///:memory:', SECRET_KEY='great-works-test', MUSIC_AUTOREFRESH='0')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bs4 import BeautifulSoup
from sqlalchemy import event
from app import app, db
import fineart_auth as auth
from music_works import ROOT, load_works, load_work

HOST = 'https://thegreatgallery.art'


class GreatWorksChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config['TESTING'] = True
        cls.data = load_works()
        cls.patcher = patch('app.get_site_visits', return_value=0)
        cls.patcher.start()

    @classmethod
    def tearDownClass(cls):
        cls.patcher.stop()

    def setUp(self):
        self.client = app.test_client()

    def get(self, path):
        return self.client.get(path, base_url=HOST)

    def test_complete_and_attributed_catalogue(self):
        works = self.data['works']
        self.assertEqual(len(works), 700)
        self.assertEqual(len({w['id'] for w in works}), 700)
        self.assertEqual(set(json.loads(Path('music_works_build/selection.json').read_text())), {w['id'] for w in works})
        counts, revisions = Counter(), set()
        for w in works:
            with self.subTest(work=w['id']):
                self.assertRegex(w['id'], r'^[a-z0-9-]+$')
                self.assertLessEqual(len('work:' + w['id']), 120)
                e = load_work(w['id'])
                paragraphs = [p for s in e['sections'] for p in s['paragraphs']] + e['reception']
                count = sum(len(p.split()) for p in paragraphs)
                self.assertGreaterEqual(count, 200)
                self.assertEqual(count, e['word_count'])
                self.assertFalse(any(re.search(r'\{\{|\}\}|<ref|\[\[|^\*', p) for p in paragraphs))
                self.assertTrue(e['source']['url'].startswith('https://en.wikipedia.org/w/index.php?oldid='))
                self.assertNotIn(e['source']['revision'], revisions)
                revisions.add(e['source']['revision'])
                self.assertTrue(e['interpreter_note'])
                for section, note in [('interpretations', 'interpretation_note'), ('sound', 'sound_note')]:
                    self.assertTrue(e[section], section)
                    for recording in e[section]:
                        for field in ['title', 'performers', 'label', note]:
                            self.assertTrue(recording[field].strip(), field)
                        self.assertTrue(recording['source'].startswith('https://'))
                counts[w['composer']] += 1
        self.assertEqual(len({w['era'] for w in works}), 7)
        for c in self.data['composers']:
            self.assertEqual(c['count'], counts[c['id']])
            self.assertTrue(c['bio'], c['name'])

    def test_every_work_route_and_attribution(self):
        for w in self.data['works']:
            r = self.get('/music/great-works/' + w['id'])
            self.assertEqual(r.status_code, 200, w['id'])
            self.assertIn(b'creativecommons.org/licenses/by-sa/4.0/', r.data)
            self.assertNotIn(b'being researched', r.data)
            self.assertIn(('data-gallery-id="work:' + w['id'] + '"').encode(), r.data)

    def test_discovery_and_gallery_host_links(self):
        for path in ['/music', '/music/history', '/music/practice', '/music/great-works/about']:
            r = self.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn(b'href="/music/great-works"', r.data)
        r = self.get('/music/great-works')
        self.assertIn(b'https://thegreatgallery.art/music/great-works', r.data)
        self.assertNotIn(b'href="https://theburrowowls.com', r.data)
        self.assertEqual(self.get('/music/great-works/').status_code, 200)
        for path in ['/music/great-works/not-a-work', '/music/great-works/../../private']:
            self.assertEqual(self.get(path).status_code, 404)

    def test_filters_pagination_and_invalid_input(self):
        soup = BeautifulSoup(self.get('/music/great-works?q=dvorak&type=Concertos').data, 'html.parser')
        cards = soup.select('.gw-card')
        self.assertTrue(cards)
        self.assertTrue(all('Dvořák' in c.get_text() and 'Concertos' in c.get_text() for c in cards))
        soup = BeautifulSoup(self.get('/music/great-works?q=beethoven&page=2').data, 'html.parser')
        self.assertEqual(len(soup.select('.gw-card')), 30)
        self.assertTrue(all('q=beethoven' in a['href'] for a in soup.select('.gw-pagination a')))
        self.assertIn(b'gw-empty', self.get('/music/great-works?q=nonexistentzzzzz').data)
        for query in ['?page=-9', '?page=999999', '?page=oops&era=bad&type=bad&sort=bad', '?q=%3Cscript%3E']:
            self.assertEqual(self.get('/music/great-works' + query).status_code, 200)

    def test_public_browsing_has_no_sql_or_scraping(self):
        statements = []
        with app.app_context():
            engine = db.engine
            def observe(*args):
                statements.append(args[2])
            event.listen(engine, 'before_cursor_execute', observe)
            try:
                with patch('music_ingest.refresh_if_stale') as refresh:
                    for path in ['/music/great-works', '/music/great-works/about', '/music/great-works/' + self.data['works'][0]['id']]:
                        self.assertEqual(self.get(path).status_code, 200)
                    refresh.assert_not_called()
            finally:
                event.remove(engine, 'before_cursor_execute', observe)
        self.assertEqual(statements, [])

    def test_signed_in_save_persists_and_removes(self):
        auth._attempts.clear()
        form = BeautifulSoup(self.get('/signup').data, 'html.parser')
        r = self.client.post('/signup', base_url=HOST, data=dict(
            username='greatworkstest', display_name='Music listener', password='local-test-password-123',
            password2='local-test-password-123', csrf=form.select_one('[name=csrf]')['value']))
        self.assertEqual(r.status_code, 302)
        work = self.data['works'][0]
        page = self.get('/music/great-works/' + work['id'])
        self.assertIn('no-store', page.headers['Cache-Control'])
        config = json.loads(BeautifulSoup(page.data, 'html.parser').select_one('#gallery-config').string)
        payload = {'add': {'music': ['work:' + work['id']]}}
        self.assertEqual(self.client.post('/api/gallery', base_url=HOST, json=payload).status_code, 400)
        r = self.client.post('/api/gallery', base_url=HOST, json=payload, headers={'X-CSRF-Token': config['csrf']})
        self.assertEqual(r.status_code, 200)
        self.assertIn('work:' + work['id'], self.get('/api/gallery').json['ids']['music'])
        gallery = self.get('/my-gallery')
        self.assertIn(('/music/great-works/' + work['id']).encode(), gallery.data)
        self.assertIn(b'Great Works', gallery.data)
        removed = self.client.post('/api/gallery', base_url=HOST,
            json={'remove': {'music': ['work:' + work['id']]}}, headers={'X-CSRF-Token': config['csrf']})
        self.assertEqual(removed.json['counts']['music'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)

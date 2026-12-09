"""Apply reviewed country/primary-language data from research_metadata.py.

The research report is intentionally separate from publication. All multilingual
records require an explicit editorial decision: brief foreign-language passages
are not treated as primary languages. Source revision links travel with the data.
Run research_metadata.py first; neither command is needed by the live Flask app.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = Path('/private/tmp/gallery-film-origins-report.json')
DATA = ROOT / 'data/films/films.json'

# Reviewed primary dialogue languages, not every language appearing in a film.
# Leone's two films have distinct Italian and English original release versions.
# Playtime uses French/English throughout; Shoah is a multilingual oral history.
PRIMARY_LANGUAGES = {
    'a-man-escaped-1956': ['French'],
    'the-bridge-on-the-river-kwai-1957': ['English'],
    'the-seventh-seal-1957': ['Swedish'],
    'the-big-country-1958': ['English'],
    'the-diary-of-anne-frank-1959': ['English'],
    'judgment-at-nuremberg-1961': ['English'],
    'the-great-escape-1963': ['English'],
    'the-shop-on-main-street-1965': ['Slovak'],
    'andrei-rublev-1966': ['Russian'],
    'the-battle-of-algiers-1966': ['Arabic', 'French'],
    'the-sand-pebbles-1966': ['English'],
    'the-good-the-bad-and-the-ugly-1966': ['Italian', 'English'],
    'playtime-1967': ['French', 'English'],
    'once-upon-a-time-in-the-west-1968': ['Italian', 'English'],
    'army-of-shadows-1969': ['French'],
    'z-1969': ['French'],
    'tora-tora-tora-1970': ['English', 'Japanese'],
    'the-french-connection-1971': ['English'],
    'solaris-1972': ['Russian'],
    'the-godfather-part-ii-1974': ['English', 'Sicilian'],
    'a-bridge-too-far-1977': ['English'],
    'sorcerer-1977': ['English'],
    'the-deer-hunter-1978': ['English'],
    'reds-1981': ['English'],
    'gandhi-1982': ['English'],
    'fanny-and-alexander-1982': ['Swedish'],
    'once-upon-a-time-in-america-1984': ['English'],
    'the-killing-fields-1984': ['English', 'Khmer'],
    'brazil-1985': ['English'],
    'shoah-1985': ['English', 'French', 'German', 'Hebrew', 'Polish', 'Yiddish'],
}
# These production attributions were also checked against specialist sources.
ADDITIONAL_SOURCES = {
    'autumn-sonata-1978': ['https://www.ingmarbergman.se/en/production/autumn-sonata'],
    'superman-1978': ['https://catalog.afi.com/Catalog/moviedetails/57040'],
    'aguirre-the-wrath-of-god-1972': ['https://cineuropa.org/en/film/401198/'],
    'the-shop-on-main-street-1965': ['https://en.wikipedia.org/wiki/The_Shop_on_Main_Street#Language'],
    'the-killing-fields-1984': ['https://cambodia-cfc.org/movies/the-killing-fields-1984/'],
    'the-godfather-part-ii-1974': ['https://catalog.afi.com/Film/54026-THE-GODFATHERPARTII'],
}


def main():
    films = json.loads(DATA.read_text())
    report = {item['id']: item for item in json.loads(REPORT.read_text())}
    for film in films:
        item = report[film['id']]
        countries = item['countries']
        listed = item['listed_languages']
        assert countries and listed, film['id']
        assert all(value and not any(c in value for c in '{}<>|*') for value in countries + listed), film['id']
        if len(listed) > 1:
            assert film['id'] in PRIMARY_LANGUAGES, f'Review primary languages for {film["title"]}'
        primary = PRIMARY_LANGUAGES.get(film['id'], listed)
        assert set(primary) <= set(listed), film['id']
        film.update(countries=countries, primary_languages=primary,
                    origin_source=item['source'], origin_checked='2026-12-09')
        if film['id'] in ADDITIONAL_SOURCES:
            film['origin_additional_sources'] = ADDITIONAL_SOURCES[film['id']]
        if film['id'] in ('the-good-the-bad-and-the-ugly-1966', 'once-upon-a-time-in-the-west-1968'):
            film['language_note'] = 'Italian and English release versions'
    DATA.write_text(json.dumps(films, ensure_ascii=False, indent=2) + '\n')
    print(f'Applied reviewed origin metadata to {len(films)} films.')


if __name__ == '__main__':
    main()

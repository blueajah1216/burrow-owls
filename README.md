# The Great Gallery

This repository serves `https://thegreatgallery.art`. The Burrow Owls website is
being retired; all new work belongs on the gallery domain. See [PROJECT_MEMORY.md](PROJECT_MEMORY.md)
for the user's standing direction and public music paths.

`/about` introduces Richard Phillips in Seattle, Washington, explains the free
Gallery, and links to account creation and his email for ideas and feature
requests. It is linked from every collection's navigation.

## Film — the cinema library

`https://thegreatgallery.art/film` is the main film page, with 3,000 unique
features released from 1930 through 2026. The charcoal-and-gold library combines
competitive Oscar-winning features, Richard's 165 classics, audience favourites
ranked by a vote-weighted TMDB score, and a reserved world-cinema selection.
Every record has a poster, year, runtime, genres and original language; audience
scores and vote counts are shown where present. Countries are also displayed.
Each film has an “Add to my gallery” control in the library and Richard's guide.
Both use one canonical film ID, so a movie is saved only once. Saved poster cards
appear under Films in `/my-gallery` and link to `/film/p/<film_id>`; guest picks
transfer on sign-up/login using the existing account system. Richard's watched
checklist remains separate from gallery saves.

Search matches titles, original titles, languages, countries, genres and Oscar
recipients. Combine release years, genre, language, audience score, Oscar
category and ceremony years. The Best Actor and Best Actress shortcuts each
include all 50 winners from the 1977–2026 ceremonies. Ceremony years are separate
from release years. Results paginate at 36 films; normal GET forms and links
also work without JavaScript, and filter state survives pagination.

- `data/films/library.json`: compiled, offline catalogue; no API key or network
  metadata requests at runtime. Most new posters load from TMDB's image CDN.
- `films_build/build_library.py`: deterministic selection and award matching by
  IMDb ID, using the public TMDB snapshot and DLu's BSD-licensed Oscar records.
  Inputs are `/private/tmp/gallery-film-library/tmdb.zip` and `oscars.tsv`;
  download URLs and SHA-256 hashes are in `films_build/library_sources.json`.
- `films_build/library_supplement.json`: reviewed, source-linked recent Oscar
  winners and current releases that had stale/incomplete bulk metadata.
  `supplement_library.py` documents the paced Wikipedia research workflow.
- `/film/selection`: selection method, rating definitions, award coverage,
  sources, TMDB attribution and poster credits. A missing audience score stays
  unavailable; it is never inferred from Oscar wins or replaced by zero.
- `.venv/bin/python films_build/verify_library.py`: offline data/route checks,
  including every latest-50 acting ceremony, pagination and redirects.
- `node films_build/verify_library_browser.cjs`: desktop/mobile browser QA on a
  disposable local Flask instance at port 5059, using the actual Gallery Host.

### Richard's Classic Cinema Guide

`https://thegreatgallery.art/film/richard` preserves all 165 films from Richard's
1955–1985 guide, preserving its notes, approximate runtimes, three era chapters,
and 33 original gold-marked recommendations. Each film lists its production
country or countries and primary original-release language or languages. Search
matches titles, genres, years, countries, languages and notes; era, genre and
recommendation/watched filters combine. Year
and film anchors support direct links. The watched checklist is stored only in
this browser (`gg-cinema-watched-v1`), separately from Gallery account saves.
The full chronological guide and year links also work without JavaScript.
Old `/films` URLs permanently redirect to `/film/richard`, preserving queries
and browser fragments. Existing checklist keys, film IDs and poster paths are
unchanged. All shared Films navigation now opens `/film`.

- `films.py`, `templates/films/`, `static/films/`: route and responsive dark page.
- `data/films/films.json`: film content plus individual film/poster source URLs.
- `static/films/posters/`: small cached images, each linked to its source credit;
  poster copyrights remain with their respective rights holders.
- `films_build/import_guide.py /path/to/guide.pdf`: optional PDF rebuild, requiring
  PyMuPDF at build time only; preserves existing poster metadata.
- `films_build/fetch_posters.py --download`: optional Wikipedia/Wikimedia poster
  refresh with paced requests, on-disk caching, and a hard stop on 403/429.
- `films_build/research_metadata.py`: fetches the matched film pages' country and
  language infobox fields into a temporary source report. `apply_metadata.py`
  applies reviewed primary-language decisions, preserves co-production and
  historical country names, and stores a source revision and review date per
  film. These are build-time tools; the page makes no external metadata requests.
- `node films_build/verify_browser.cjs`: checks the real Gallery Host middleware,
  poster decoding, filters, checklist persistence, anchors, no-JS browsing and
  responsive layouts. Use a disposable local Flask server on port 5059 with
  `MUSIC_AUTOREFRESH=0 DATABASE_URL=sqlite:///:memory:` and a local `SECRET_KEY`.

No new runtime dependencies, API keys or database tables are needed. The page
is linked from the painting, photography and practice menus and music header.

## Music — three equal sections

`thegreatgallery.art/music` is a landing page with three matching links:

- **Concerts** — `/music/concerts`, the Seattle-area concert calendar.
- **Music history** — `/music/history`, with composers and works beneath it.
- **Practice** — `/music/practice` (locally `/fineart/music/practice`), the four-part singing room.

Painting and photography menus link to the music landing page. Each music section
links back to the overview and across to its siblings. Performance search at
`/music/search` is a supporting feature of concerts. The landing page loads neither
the songbook/player nor concert data, and does not trigger concert scraping.

### Music practice

The songbook has 92 titles, including 18 Jewish songs and 22 world folk songs,
plus the original carols, hymns/spirituals, familiar children's tunes and four
anthem/patriotic songs. The Anthems collection includes O Canada (current English
lyrics) and The Star-Spangled Banner (first verse), with new practice harmonies.
Jewish and world collections
have shortcut buttons; search also matches origins, Hebrew titles, and alternate
spellings. The default song is Hava Nagila, and existing song links still work.
Thirty-five settings come from the Open Hymnal archive and retain their original
public-domain statements in `data/choir/sources/`. Fifteen simple new educational
harmonizations, 40 added folk-song settings and two added anthem settings are dedicated under CC0.
These are educational practice settings, not historical editions.
Jingle Bells and Oh! Susanna are explicitly chorus-only.
The library does not include recent copyrighted pop songs.

- `choir.py`, `templates/choir/`, `static/choir/`: routes, responsive page and player.
- `data/choir/library.json`: compiled score/credit catalog, served by Flask.
- `.venv/bin/python choir_build/build_library.py`: deterministic, offline rebuild.
- `choir_build/folk_manifest.json` and `folk_melodies.json`: reviewed melody
  references, source URLs/hashes, origin/search metadata, and pitch/rhythm inputs.
  `arrange_folk.py` adds new harmony without using source accompaniments. Original
  melody pitches and rhythms are checked against the generated soprano line;
  a few documented octave/key transpositions make high instrumental references
  more comfortable to sing. Traditional rounds receive new harmonies here.
  The new scores are educational Western SATB settings, not claims about how
  a culture traditionally performs its music. Goldfarb's 1918/1927 songs are
  identified as public domain in the United States.
- abcjs 6.7.2 is bundled locally under its MIT license in `static/choir/vendor/`.
- Web Audio plays guide tones from the same parsed MIDI note events used by the
  score. An audio-clock cursor follows playback; mute/solo, backing practice,
  40–120% tempo, seeking, pause, restart and looping work without remote samples.
- MIDI export includes all four parts at the original tempo; printing paginates
  between systems. Individual source scores and credits are available on the page.
- No microphone, recording, new database tables or new Python dependencies.

For regression checks, run a local Flask server on port 5057 and
`node choir_build/verify_browser.cjs` with the existing workspace Playwright and
installed Google Chrome. Set `CHOIR_TEST_URL` or `CHOIR_TEST_ARTIFACTS` to override
the URL or screenshot directory. It checks all 92 scores for four voices and
matching visual/audio duration, controls, filtering, MIDI and mobile overflow.
`node choir_build/verify_library.cjs` separately checks all source files and the
42 added melody transcriptions against their generated notes and rhythms.


## /music/concerts — Seattle classical concert calendar

Calendar (day / week / month) of classical concerts in the Seattle region, plus piece search
(`/music/search?q=beethoven+7`).

The calendar is **Seattle-area only**, labeled “Seattle concerts” in navigation,
and shares the Gallery music-history layout. The separate performance search has
worldwide scope. Legacy music links on the Burrow Owls domain redirect to the
Gallery, preserving query parameters; its old `/music` calendar redirects to
`https://thegreatgallery.art/music/concerts`.

### Music Through History

`/music/history` is an editorial timeline of Western classical music: 100 landmark
works, 50 composer biographies, and seven era chapters. Switch to composers with
`?view=composers`; `?era=baroque` and `?q=bach` filter either view. Piece pages live at
`/music/history/pieces/<id>` and biographies at `/music/history/composers/<id>`.
The `/music` landing page gives concerts, history, and practice equal prominence.
Gallery-host routing serves that overview directly, preserves history, concerts,
and search URLs, and maps `/music/practice` to the choir blueprint. Library JSON
and score downloads retain `/music/library.json` and `/music/sources/...`.
Verify using `Host: thegreatgallery.art`, not just localhost.

Edit `data/music_history/history.json` directly. Preserve IDs to keep links stable.
Work `year` determines chronological order and era placement; `date` explains whether
the displayed year means composition, completion, publication, or premiere. Composer
chapters describe stylistic affiliations, so lifespans and individual works can cross
chapter boundaries. The selection is chronological rather than a ranked league table;
a complete collection or cycle counts as one entry. Each work has a description,
historical significance, and listening prompt. Biographies and selected work entries
link to further reading, including institutional program notes and composer catalogs.
Restart the app after editing the JSON because it is cached per worker.

Routes and data loading are in `music_history.py`, templates in `templates/music_history/`,
and styles and progressive filtering in `static/music_history/`. History requests do not
trigger concert scraping. No database migration or external API is needed. Recording
links open YouTube searches; they do not embed or host recordings.

Verification:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python music_history_build/verify_history.py
MUSIC_AUTOREFRESH=0 DATABASE_URL=sqlite:///:memory: SECRET_KEY=local-music-history-preview .venv/bin/python -m flask --app app run --host 127.0.0.1 --port 5058
# In another terminal, with the preview running:
node music_history_build/verify_browser.cjs
```

The route checks use an in-memory database and a mocked visitor counter. Browser
screenshots go to `/private/tmp/music-history-qa/`.

### Great Works

`https://thegreatgallery.art/music/great-works` contains 700 curated repertoire
selections by 98 composers, from medieval polyphony to living composers. Search
and combine period, composer and ensemble/form filters; browsing is paginated.
Each work has at least 200 words of attributed reference reading, composer
context, performance history and separate interpretation and recorded-sound
guides. Cycles can count as one selection. Release notes distinguish complete
scores, suites, alternate scorings and remasters. These are research-based
recommendations, not Gallery listening tests. Streaming links are deferred.

The music landing page, history and shared music navigation link to the library.
Works save to the existing private gallery using `music` IDs prefixed `work:`;
there is no account/database migration. Runtime reads a cached small index and
loads essays individually; it adds no public browsing SQL or external requests.
Routes: `music_works.py`; templates/styles: `templates/music_works/` and
`static/music_works/`. Restart workers after changing the checked-in JSON.

`music_works_build/selection.json` fixes the published 700 IDs.
`recordings.py` contains sourced, explicitly scoped release selections. The
builder needs research-only `mwparserfromhell` (currently installed under
`/private/tmp/great-works-python`); Flask has no new dependency. Research inputs
and API caches stay outside git in `/private/tmp/great-works-research/`.
Download the public-domain Open Opus work dump from
`https://api.openopus.org/work/dump.json` to `/private/tmp/great-works-openopus.json`
before collecting a fresh research cache. Preserve the checked-in texts and their
revision links when merely updating a recording recommendation.

```sh
# Research only: fetch Open Opus input first; see research.py --help.
.venv/bin/python music_works_build/research.py --direct
.venv/bin/python music_works_build/research.py --composers
.venv/bin/python music_works_build/build.py
.venv/bin/python music_works_build/verify_works.py
# With the isolated port-5058 preview running:
node music_works_build/verify_browser.cjs
```

`build.py --draft` is an editorial research command that replaces the published
index with the larger candidate pool. Always rebuild without `--draft` before
QA or deployment. Do not commit unused draft essays. Work texts and composer
excerpts retain Wikipedia revision/history attribution and CC BY-SA 4.0 terms;
see `data/music_works/README.md` and the public about page. Open Opus metadata is
public domain. Recording notes are original editorial writing.

### Concert data

Data comes from per-presenter scrapers in `music_scrapers.py` (one function per source, registered with
`@scraper("Name")`). Current sources: Benaroya Hall (Seattle Symphony + guest presenters such as Seattle
Chamber Music Society, Music of Remembrance, Seattle Philharmonic), Early Music Seattle, Emerald City Music,
Seattle Choral Company, Seattle Pro Musica, Philharmonia Northwest, Cascade Symphony Orchestra,
UW School of Music.

Benaroya Hall includes Seattle Symphony performances (including family, pops, and
film concerts) and guest music events; rehearsals, talks, auditions, and hidden
listings are excluded. The scraper first opens the public calendar in a normal
`requests.Session`, then uses that same session for its POST feed and optional
program pages. This avoids losing the POST method through the venue's ordinary
session redirects. It stops on access restrictions and never bypasses a waiting room.

`data/snapshots/benaroya_hall.json` is a verified export of the official listings.
At startup, an empty upcoming Benaroya source is populated from this backup;
existing live records take precedence. Scrape failures can also use the backup.
Refresh it with `flask music-export "Benaroya Hall"` and commit the exported JSON.
Keep the original performance IDs, local dates/times, and official ticket links.
Offline regression checks: `.venv/bin/python music_history_build/verify_benaroya.py`.

    flask music-scrape                  # run every scraper (a few minutes; Benaroya's detail pages are slow)
    flask music-scrape "Early Music Seattle"
    flask music-import file.json|csv    # hand-curated events (format at top of music_ingest.py)
    flask music-demo / music-clear-demo # fake sample data for UI work

The web app refreshes automatically in a background thread when data is >24h old (disable with
`MUSIC_AUTOREFRESH=0`). A scraper that fails or returns nothing never deletes that source's existing events.

To add a presenter: write a generator yielding event dicts (see `music_ingest.upsert`) and decorate it with
`@scraper`. Prefer, in order: an official feed (.ics / JSON API the site's own calendar calls), schema.org
JSON-LD, then HTML parsing. Be polite (fetch() sleeps and honours 429s) and never bypass a waiting room or login.


## /fineart — The Great Gallery

A standalone-styled (blue + gold) gallery of ~1,350 famous public-domain paintings from 1700–1929, grouped into 9
"rooms" (genres) and 23 "collections" (Art for Kids, Jewish artists, Canada, Norway, USA, and a dozen+ other countries), each with a kid-friendly "why it's great" paragraph and a short artist bio.

- Collections are built from `fineart_build/select_cols.py` (Wikidata nationality/ethnicity + per-artist caps, ranked by fame) and the
  hand-picked `out/kids.json` (100 paintings, each with a "look closer" prompt). New works are `base3.json` + `out/new_*.json`;
  extra bios in `out/artists_03.json`; `out/text_patch.json` corrects blurbs after visual review; `out/fixes.json` holds title/year fixes,
  `n` (hide as mature) and `drop` flags. Rebuild everything with `python3 fineart_build/build_data.py`.
- `fineart.py` — Flask blueprint (`/fineart`, `/collections`, `/collection/<slug>`, `/fineart/p/<id>`, `/fineart/artist/<id>`, `/random`, `/today`, `/data.json`).
- `data/fineart/gallery.json` — the compiled dataset the site serves (rebuild with `python3 fineart_build/build_data.py`).
- `fineart_build/` — how the data was made: `base2.json` (Wikidata facts + Wikimedia Commons image info, ranked by
  number of Wikipedia language editions as a "fame" score), `out/*.json` (hand-written text; a painting with no entry
  is left out of the site), `out/fixes.json` (title/year corrections). `images.py`/`assemble.py` are the fetch steps.
- Images are hotlinked from Wikimedia Commons thumbnails (500/960/1280/1920px); each painting links to its Commons page.
- Each painting page also shows where it hangs (`out/locations.json`, built by `loc.py` → `loc2.py` → `loc3.py` from Wikidata's
  collection/location data plus hand-checked fixes) and three print-shop search links (budget Etsy, mid-range Fine Art America,
  high-end Meisterdrucke; see `print_links()` in `fineart.py`).
- Paintings that show nudity are flagged (`n`) and hidden unless the visitor ticks "Include nudes".

### Create your gallery — shared accounts

`fineart_auth.py` provides one username/password account across paintings, photography,
music, and films. Prominent “Create your gallery” / “My gallery” controls appear throughout
the site. `/signup`, `/login`, `/account`, and `/my-gallery` are the public gallery-domain
paths. The private collection combines paintings, photographs, music-history works,
practice songs, and films, with type filters, search, and pagination. Account settings include
display name, password changes, painting-profile privacy, logout, and account deletion.

`db.create_all()` creates `fa_users`, the original `fa_favorites` painting table,
`fa_profiles`, and additive `fa_saved_items` for photography, music, and films. Films
use the existing string-valued kind column and require no schema migration. Existing accounts,
passwords, and painting favorites remain valid. Existing opt-in Art Lovers pages continue
to publish paintings only; photo, music, and film saves stay private. Authenticated HTML and
favorites APIs are private/no-store; account pages are excluded from analytics and indexing.

`static/gallery/gallery.js` manages browser favorites and account syncing. Guest picks
made with the new UI transfer on login/signup; older browser-only favorites get an explicit
import prompt in My gallery/account settings. Account-owned caches are replaced by server
state on navigation, so removals on another device are preserved. Logging out clears all
four browser caches. The legacy painting API remains compatible. Save forms also work
without JavaScript when logged in.

`node gallery_build/verify_film_saves.cjs` checks film saves against a disposable
local Flask server on port 5059 with the real Gallery Host header: guest import,
shared library/guide identity, Films filtering/search, cross-device removal,
error/retry, no-JS forms, logout/account isolation, and responsive screenshots.
Use a temporary file-backed SQLite URL for this browser session (for example,
`DATABASE_URL=sqlite:////private/tmp/gallery-film-saves-browser.sqlite`), with
`MUSIC_AUTOREFRESH=0` and a local `SECRET_KEY`. Chrome resolves the Gallery hostname
to loopback for the test, including redirects. The file-backed database survives
connection recycling during longer manual reviews; no live account data is used.

QA: `.venv/bin/python gallery_build/verify_accounts.py` uses an isolated in-memory
database. `node gallery_build/verify_browser.cjs` exercises guest saving, signup/import,
syncing, error recovery, account isolation, and desktop/mobile layouts against the local
preview on port 5058; screenshots go to `/private/tmp/gallery-qa`. For browser QA,
include `GALLERY_HOSTS=127.0.0.1,thegreatgallery.art GALLERY_CANONICAL_HOST=127.0.0.1`
when starting the local server, so redirects and test account writes stay on localhost.
Python route tests exercise the real `thegreatgallery.art` Host header separately.

### Crawler traffic and performance

`galleryhost.py` rejects the specifically identified `meta-externalagent` and
`PetalBot` crawler user agents before Flask/session/database work. Both can still
read `/robots.txt`, which disallows them on gallery and legacy domains. Search
engines, Reddit, and Facebook link-preview agents are unaffected. This is a narrow
traffic control based on observed user agents, not proof of a bot's identity.

Login/signup links use a validated, flattened return destination instead of nesting
the current auth URL inside another `next` parameter. Account links are marked
`nofollow`, and auth pages carry `noindex, nofollow` in HTML and response headers.
This prevents the unbounded auth URL combinations seen in production crawler logs.
`gallery_build/verify_accounts.py` covers the crawl loop and the early rejection;
the browser check follows header login links repeatedly to verify they stay bounded.

Env vars on Render: `DATABASE_URL` (Postgres — SQLite files don't survive deploys) and `SECRET_KEY` (required).

### Gallery visitor analytics

Umami Cloud tracks public pages on **thegreatgallery.art** only: paintings, games,
photography and music practice. The private dashboard is at https://cloud.umami.is/.
The website ID in `galleryhost.py` is public; it is separate from the account ID.
`UMAMI_WEBSITE_ID` optionally overrides it; setting it to an empty value disables tracking.
The family site, Render preview hosts and account/profile pages have no tracker.
Search parameters, URL fragments and referrer queries are removed. No login IDs,
form contents, microphone data or session replay are sent. The tracker respects
Do Not Track and Umami's `localStorage['umami.disabled'] = '1'` opt-out.

Umami reports estimated unique visitors, approximate countries/regions/cities,
popular pages and visit duration. Visitors are browser/network estimates, not a
count of identifiable people. VPNs and blockers affect results. Standard visit
duration is based on event timestamps and can include gaps between events.
For time on a single practice page, `static/fineart/analytics.js` sends an
`engagement` event with numeric `seconds` and a `section` (paintings, photography,
games, music). Sum `seconds` in event data to see visible-page time; divide by
visits for a per-visit estimate. These are incremental batches every 60 seconds
and when a page is hidden or left, not cumulative totals. Hidden tabs add no time;
visible time does not prove attention. Final seconds may be lost on abrupt exit.
Engagement events count toward the plan's event limit and affect bounce/visit
duration metrics; pageview events remain separate. Counts begin after deployment.

QA: with Flask serving port 5057, run `node analytics_build/verify_browser.cjs`.
It loads the official tracker but intercepts all collection requests so test
visits do not appear in the live dashboard, and saves screenshots under
`/private/tmp/gallery-analytics-qa`.

### /fineart/history — Art Through History

A tree-shaped timeline (`/fineart/history`) of 43 events from the Persian Wars to the Moon landing and the Vietnam War, each with an event page (`/fineart/history/<slug>`) of ~10–18 artworks; paintings link back to their events ("Part of history").
Data: `data/fineart/history.json`, built by `fineart_build/build_data.py` from `fineart_build/hist/` (`events.py`, `events_text.py`, `picks_a.py`/`picks_b.py`, `resolved.json`) plus `base4.json` and the hand-written text in `fineart_build/out/hist_*.json`.
Works after 1929 are limited to public-domain sources (US-government art and photographs, NASA, Canadian war art), so the later events lean on those.

### /fineart collections: styles & movements

`fineart_build/styles/` holds `styles_rules.py` (artist/period rules for Impressionism, Romanticism, etc., capped per artist) and `abstract_picks.py` (the six sections of the Abstract Art collection). `build_data.py` turns them into `group: "styles"` collections; new abstract works are added by `styles/add_styles.py` into `base4.json`, with text in `out/style_*.json`.

## Museums (`/fineart/museums`)

A world map of ~107 great art museums with continent zoom, plus a page per museum (`/fineart/museum/<slug>`)
with a description, history, top pieces and the gallery's paintings held there.

- Source text: `fineart_build/museums/src_*.py` (hand-written; `aliases` must match the gallery's venue strings, `l[0]`).
- `python3 fineart_build/museums/build_museums.py` fetches coordinates and photos from Wikipedia (cached in `coords.json`),
  links gallery paintings by venue, and writes `data/fineart/museums.json`.
- `fineart_build/museums/build_map.py` turns world-atlas TopoJSON (download `countries-110m.json` into that folder first)
  into `static/fineart/world.json`, the simple SVG map used by `static/fineart/museums.js`.

## Old masters (1426–1725)

About 1,000 paintings from 600 to 300 years ago (Early Renaissance through the early Rococo) were added from Wikidata/Commons
by `fineart_build/old/`: `cands.py` (candidates by year, ranked by Wikipedia sitelinks) → `add_old.py` (per-artist cap, Commons image
info, artists; drops CC BY / BY-SA photos) → `loc_old.py` (venues) → hand-written texts in `out/old_NN.json` (from `t00.py`–`t09.py`) and
bios in `out/old_artists_NN.json` (`a00.py`–`a02.py`), then `build_data.py`. Style collections for the era (Renaissance, Baroque,
Dutch Golden Age) live in `styles/styles_rules.py`.

## The Great Gallery — Photography (`/photography`)

A sister site to the paintings gallery: photographs from 1826 to today, traced through seven eras, with kid-friendly texts, photographer bios, collections and a timeline. Served at `thegreatgallery.art/photography` (and `/photography` on any host).

- `photography.py` — blueprint (`/photography`), data in `data/photo/gallery.json`, templates in `templates/photo/`, assets in `static/photo/` (green theme of the paintings CSS).
- Everything shown is public domain, CC0 or freely licensed (CC BY / BY-SA, with the credit shown). Images are hot-linked from their source (Art Institute of Chicago, Cleveland Museum of Art, Library of Congress, NASA, Wikimedia Commons); each page links to the source and a hi-res download.
- Build: `fineart_build/photo/*.py` fetch candidates (museum open-access APIs, NASA, Commons), `unify.py` merges them, `select_.py` + `freeze.py` choose `work.json`; texts are hand-written in `photo_build/texts/t*.py`; `photo_build/build_data.py` assembles the JSON (eras, milestones and photographer bios live in `photo_build/meta.py`, `artists_a.py`, `artists_b.py`).

## Backing up hi-res originals to Backblaze B2

`backup/backup_hires.py` copies the hi-res original of every photo (or painting) to a private B2 bucket as a fallback in case the external links break. It is not used by the site. Set `B2_KEY_ID`, `B2_APP_KEY`, `B2_BUCKET` and `B2_ENDPOINT`, then run `.venv/bin/python backup/backup_hires.py --site photo --dry-run` (sizes only) and again without `--dry-run` to upload. It is resumable, waits between downloads from the same host and stops on 403/429 instead of retrying.

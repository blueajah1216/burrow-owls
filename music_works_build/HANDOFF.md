# Great Works — implemented and verified locally

Resumed at the user's request on November 22, 2026. The user subsequently
requested a commit and push; consult git history for the resulting revision.
Future commits/pushes still require the user's request. Preserve the
PROJECT_MEMORY.md hosting decision: Render and
Neon with the authorized $10/month allowance add-on; no Google Cloud migration.

## Published local selection

- /music/great-works: 700 selections by 98 composers, all seven periods.
- Every essay has at least 200 work-specific words; 544,924 reference words total.
- Every published work has both interpretation and sound/edition selections,
  performer/interpreter notes, composer biography and revision-level attribution.
- The readings are abridged Wikipedia CC BY-SA 4.0 material, clearly credited;
  do not describe them as original Gallery-authored essays. Recording notes are
  original research-based suggestions, not Gallery listening tests.
- Streaming links remain deferred.
- selection.json fixes the published IDs. The raw research pool is larger and
  incomplete; build.py --draft is editorial-only and must never be deployed.
- Only the 700 published essays remain under data/music_works/essays. Unused
  drafts were moved to /private/tmp/great-works-unused-2026-11-22.

## Implementation

Routes and file caches: music_works.py, registered by music.py. Templates/styles:
templates/music_works/ and static/music_works/. Discovery links on /music,
history and shared music navigation; the three equal destination cards remain.
Existing private gallery uses music IDs prefixed work:, with no DB migration.
Catalogue requests read the cached small index; essays are loaded individually.
Public Great Works browsing adds neither SQL nor concert scraping.

Research/build: research.py, build.py, additions.json, recordings.py,
selection.json. Research input/cache: /private/tmp/great-works-openopus.json and
/private/tmp/great-works-research/. Research-only mwparserfromhell installation:
/private/tmp/great-works-python. No new Flask runtime dependency. Requests use an
honest User-Agent, per-host delays and stop on 403/429.

Parser removes quotation blocks BEFORE splitting paragraphs to avoid leaking
unclosed templates or extended third-party quotations. Numbered/title/composer
checks and article deduplication prevent generic pages and duplicate inflation.
Giazotto's Adagio attribution is corrected. Mozart's misattributed Symphony 37
and composer-biography pages mistaken for works are excluded. Rebecca Clarke's
biography uses the explicitly disambiguated composer article.

## Verification

Passed:
- verify_works.py: six checks covering all 700 detail routes, content minimum,
  complete recording fields, attribution, unique revisions, filters/pagination,
  canonical Gallery Host routing, no public SQL/scraping, CSRF and signed-in
  favorite persistence/removal.
- Existing verify_accounts.py: 15 checks.
- Existing verify_history.py: eight checks, including three equal landing cards.
- Existing verify_benaroya.py: seven checks.
- Headless Chrome verify_browser.cjs: discovery, search, combined filters,
  section links, guest saves/reload, signup and saved-work gallery, no-JS
  browsing, desktop and 768/390/320px layouts. Screenshots:
  /private/tmp/great-works-qa/. Desktop/mobile detail and recording layouts and
  signed-in gallery were visually inspected.
- Python compilation and git diff --check passed.

README and data/music_works/README.md document rebuilding, licensing and scope.
Restart application workers after changes to cached JSON. The isolated preview
uses in-memory SQLite; restart before account QA if idle for about five minutes.
Never point account test scripts at production.

Do not add unrelated local .DS_Store files, burrowowls.db, site_visits.txt,
test_route.py, AGENTS.md/CLAUDE.md symlinks or credentials. Preserve the repository's
required commit trailer if the user later requests a commit.

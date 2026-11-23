# Great Works data and attribution

The published index contains 700 editorial selections. Complete cycles may count
as one entry. `music_works_build/selection.json` is the stable publication list;
keep IDs stable because they appear in URLs and private saved galleries.

## Text licences

The `sections`, `reception`, `teaser` and some composer `bio` text are selected or
abridged from English Wikipedia articles. Each essay's `source` contains the exact
revision ID, revision URL, date and contributor-history URL. Composer excerpts
retain their revision URL in `source`. Contributors are credited on every public
work page and on `/music/great-works/about`.

These readings remain **Creative Commons Attribution–ShareAlike 4.0**:
https://creativecommons.org/licenses/by-sa/4.0/ . Reuse must preserve attribution,
identify the abridgement and meet the licence's share-alike requirements. The
builder removes reference apparatus, media, lists and extended quotation blocks;
it selects prose and may adapt headings. This is a reference anthology, not a
claim that The Great Gallery originally authored the work essays. Some composer
biographies are the original editorial texts from the existing music-history
collection instead of Wikipedia excerpts.

Open Opus supplied public-domain work/composer metadata, supplemented by editorial
selections: https://openopus.org/ . Recording descriptions are original editorial
writing; linked label, artist, publisher and discographic sources substantiate the
release details. Music, performances and commercial audio are not hosted here and
have their own copyrights. Streaming links are deferred.

## Rebuilding

See the repository README and `music_works_build/research.py --help`. Research uses
cached Open Opus and Wikipedia inputs outside the repository and a research-only
`mwparserfromhell` installation; serving the site needs no new Python package or
external request. `build.py` publishes only the explicit selection. Its `--draft`
option is for editorial research and must not be deployed.

After a rebuild run `music_works_build/verify_works.py` and the browser verification,
and restart the application workers to clear their data caches. Keep only the
published essays in this directory. Do not commit raw API responses or unused
research drafts.

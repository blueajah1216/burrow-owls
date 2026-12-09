(() => {
  'use strict';
  const form = document.getElementById('film-filters');
  if (!form) return;
  const search = document.getElementById('film-search');
  const era = document.getElementById('era');
  const genre = document.getElementById('genre');
  const view = document.getElementById('view');
  const count = document.getElementById('result-count');
  const reset = document.getElementById('reset-filters');
  const empty = document.getElementById('empty-state');
  const notice = document.getElementById('storage-notice');
  const cards = [...document.querySelectorAll('.film-card')];
  const groups = [...document.querySelectorAll('.year-section')];
  const yearLinks = [...document.querySelectorAll('[data-year-link]')];
  const key = 'gg-cinema-watched-v1';
  const ids = new Set(cards.map(card => card.dataset.id));
  let watched = new Set();
  const normalize = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']/g, '');
  cards.forEach(card => card.searchText = normalize(card.dataset.search));
  function readStorage() {
    try {
      const saved = JSON.parse(localStorage.getItem(key) || '[]');
      watched = new Set(Array.isArray(saved) ? saved.filter(id => ids.has(id)) : []);
    } catch (_) {
      watched = new Set();
      notice.hidden = false;
    }
  }
  function updateChecklist() {
    cards.forEach(card => {
      const checked = watched.has(card.dataset.id);
      card.classList.toggle('is-watched', checked);
      card.querySelector('[data-watched]').checked = checked;
    });
    document.getElementById('watched-count').textContent = watched.size;
    document.getElementById('watched-progress').style.width = `${watched.size / cards.length * 100}%`;
  }
  function activeFilters() { return !!(search.value.trim() || era.value || genre.value || view.value); }
  function updateUrl() {
    const url = new URL(location.href);
    for (const [name, value] of [['q', search.value.trim()], ['era', era.value], ['genre', genre.value], ['view', view.value]]) {
      value ? url.searchParams.set(name, value) : url.searchParams.delete(name);
    }
    try { history.replaceState(null, '', url); } catch (_) { /* Filtering also works without history access. */ }
  }
  function filter(writeUrl = true) {
    const terms = normalize(search.value.trim()).split(/\s+/).filter(Boolean);
    let total = 0;
    cards.forEach(card => {
      const d = card.dataset;
      const isWatched = watched.has(d.id);
      const show = terms.every(term => card.searchText.includes(term)) && (!era.value || d.era === era.value)
        && (!genre.value || d.category === genre.value)
        && (!view.value || view.value === 'picks' && d.pick === 'true'
          || view.value === 'watched' && isWatched || view.value === 'unwatched' && !isWatched);
      card.hidden = !show;
      if (show) total++;
    });
    groups.forEach(group => {
      const n = [...group.querySelectorAll('.film-card')].filter(card => !card.hidden).length;
      group.hidden = n === 0;
      group.querySelector('.year-count').textContent = `${n} ${n === 1 ? 'film' : 'films'}`;
      const link = yearLinks.find(link => link.dataset.yearLink === group.dataset.year);
      link.hidden = group.hidden;
    });
    document.querySelectorAll('.decade').forEach(decade => {
      decade.hidden = ![...decade.querySelectorAll('a')].some(link => !link.hidden);
    });
    count.textContent = activeFilters() ? `${total} of ${cards.length} films` : `${cards.length} films in the collection`;
    reset.hidden = !activeFilters();
    empty.hidden = total !== 0;
    document.querySelector('.year-sidebar').hidden = total === 0;
    document.querySelectorAll('[data-era-link]').forEach(link => {
      link.classList.toggle('is-active', link.dataset.eraLink === era.value);
      if (link.dataset.eraLink === era.value) link.setAttribute('aria-current', 'true');
      else link.removeAttribute('aria-current');
    });
    if (writeUrl) updateUrl();
  }
  function readUrl() {
    const params = new URL(location.href).searchParams;
    search.value = params.get('q') || '';
    for (const select of [era, genre, view]) {
      const value = params.get(select.name) || '';
      select.value = [...select.options].some(option => option.value === value) ? value : '';
    }
  }
  function clearFilters() {
    form.reset();
    filter();
  }
  readStorage();
  readUrl();
  updateChecklist();
  filter(false);
  form.hidden = false;
  document.querySelectorAll('.watched-control, .progress-summary, .checklist-note').forEach(el => el.hidden = false);
  let searchTimer;
  search.addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(filter, 120); });
  form.addEventListener('submit', event => { event.preventDefault(); clearTimeout(searchTimer); filter(); });
  [era, genre, view].forEach(select => select.addEventListener('change', () => filter()));
  reset.addEventListener('click', () => { clearFilters(); search.focus(); });
  document.getElementById('empty-reset').addEventListener('click', () => { clearFilters(); search.focus(); });
  document.querySelectorAll('[data-watched]').forEach(box => box.addEventListener('change', () => {
    box.checked ? watched.add(box.dataset.watched) : watched.delete(box.dataset.watched);
    try { localStorage.setItem(key, JSON.stringify([...watched])); }
    catch (_) { notice.hidden = false; }
    updateChecklist();
    filter(false);
  }));
  document.querySelectorAll('[data-era-link]').forEach(link => link.addEventListener('click', event => {
    event.preventDefault();
    clearFilters();
    era.value = link.dataset.eraLink;
    filter();
    document.getElementById('collection').scrollIntoView({behavior: 'auto'});
    era.focus({preventScroll: true});
  }));
  // A featured film must stay reachable even when filters hide it.
  document.querySelectorAll('.hero-poster').forEach(link => link.addEventListener('click', () => clearFilters()));
  addEventListener('popstate', () => { readUrl(); filter(false); });
  addEventListener('storage', event => {
    if (event.key === key || event.key === null) { readStorage(); updateChecklist(); filter(false); }
  });
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      const entry = entries.find(entry => entry.isIntersecting && !entry.target.hidden);
      if (!entry) return;
      yearLinks.forEach(link => {
        if (link.dataset.yearLink === entry.target.dataset.year) link.setAttribute('aria-current', 'true');
        else link.removeAttribute('aria-current');
      });
    }, {rootMargin: '-5% 0px -65% 0px', threshold: 0});
    groups.forEach(group => observer.observe(group));
  }
})();

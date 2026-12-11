// Browsing works with ordinary GET forms. This only handles failed remote artwork.
(() => {
  const filters = document.querySelector('.library-filter-details');
  if (filters && matchMedia('(max-width: 620px)').matches) filters.open = false;
  const fallback = img => img.closest('.library-poster')?.classList.add('is-unavailable');
  document.addEventListener('error', event => {
    if (event.target instanceof HTMLImageElement) fallback(event.target);
  }, true);
  document.querySelectorAll('.library-poster img').forEach(img => {
    if (img.complete && !img.naturalWidth) fallback(img);
  });
})();

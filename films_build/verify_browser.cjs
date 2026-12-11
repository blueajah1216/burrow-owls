/* Start a disposable Flask instance on 5059. Requests use the real Gallery Host
 * header to verify production middleware routing. Never use a live database. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const base = process.env.FILM_TEST_URL || 'http://127.0.0.1:5059';
const artifacts = '/private/tmp/gallery-films-qa';
fs.mkdirSync(artifacts, {recursive:true});
const films = JSON.parse(fs.readFileSync('data/films/films.json'));
const errors = [];
const visible = '.film-card:not([hidden])';
async function routes(context) {
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.origin !== base) return route.abort();
    const response = await route.fetch({headers:{...route.request().headers(), host:'thegreatgallery.art'}, maxRedirects:0});
    await route.fulfill({response});
  });
}
async function width(page) {
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `Overflow at ${page.viewportSize().width}`);
}
async function collectionScreenshot(page, filename) {
  await page.evaluate(() => document.getElementById('collection').scrollIntoView({block:'start',behavior:'instant'}));
  await page.evaluate(async () => {
    const imgs = [...document.querySelectorAll('img')].filter(img => {
      const r = img.getBoundingClientRect();
      return r.bottom > 0 && r.top < innerHeight;
    });
    await Promise.all(imgs.map(img => img.decode()));
  });
  await page.screenshot({path:artifacts+'/'+filename});
}
(async () => {
  const browser = await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
  try {
    const context = await browser.newContext({viewport:{width:1440,height:1100}});
    await routes(context);
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(e.message));
    const response = await page.goto(base + '/film/richard');
    assert.equal(response.status(),200);
    await page.locator('#film-filters:visible').waitFor();
    assert.equal(await page.locator(visible).count(),165);
    assert.equal(await page.locator('.year-section').count(),31);
    assert.equal(await page.locator('.film-meta .pick-mark').count(),33);
    assert.equal(await page.locator('.film-card .poster-link img').count(),165);
    assert.equal(await page.locator('.film-origin').count(),165);
    for (const [id,countries,languages] of [
      ['pather-panchali-1955','India','Bengali'],
      ['waterloo-1970','Italy, Soviet Union','English'],
      ['autumn-sonata-1978','West Germany','Swedish'],
      ['tora-tora-tora-1970','United States, Japan','English, Japanese'],
    ]) {
      const details = page.locator(`[id="${id}"] .film-origin dd`);
      assert.equal(await details.nth(0).textContent(),countries);
      assert.equal(await details.nth(1).textContent(),languages);
    }
    assert(films.every(f=>f.countries?.length && f.primary_languages?.length && f.origin_source?.startsWith('https://en.wikipedia.org/w/index.php?oldid=')));
    // Verify every locally served poster decodes, including those below the fold.
    const images = await page.evaluate(async () => {
      const imgs = [...document.querySelectorAll('img')];
      imgs.forEach(img => img.loading = 'eager');
      await Promise.all(imgs.map(img => img.decode().catch(() => null)));
      return imgs.filter(img => !img.complete || !img.naturalWidth).map(img => img.src);
    });
    assert.deepEqual(images,[],'Broken posters');
    assert.equal(await page.locator('link[rel=canonical]').getAttribute('href'),'https://thegreatgallery.art/film/richard');
    assert.equal(await page.locator('.gg-login').getAttribute('href'),'/login?next=/film/richard');
    await width(page);
    await page.screenshot({path:artifacts+'/films-desktop.png'});
    await collectionScreenshot(page, 'collection-desktop.png');
    await page.getByRole('button',{name:'Menu',exact:true}).click();
    assert(await page.getByRole('navigation',{name:'Main menu'}).getByRole('link',{name:'Films',exact:true}).isVisible());
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#menu-btn').getAttribute('aria-expanded'),'false');
    await page.getByLabel('Search titles, genres, countries, languages or notes').fill('engineering');
    await page.waitForFunction(() => document.querySelector('#result-count').textContent !== '165 films in the collection');
    assert.equal(await page.locator(visible).count(),films.filter(f => `${f.title} ${f.note} ${f.genre}`.toLowerCase().includes('engineering')).length);
    await page.getByRole('button',{name:'Clear filters',exact:true}).click();
    await page.locator('#film-search').fill('Bengali');
    await page.waitForFunction(() => document.querySelector('#result-count').textContent === '1 of 165 films');
    assert.equal(await page.locator(visible).getAttribute('id'),'pather-panchali-1955');
    await page.getByRole('button',{name:'Clear filters',exact:true}).click();
    await page.locator('#film-search').fill('Soviet Union');
    await page.waitForFunction(() => document.querySelector('#result-count').textContent === '4 of 165 films');
    assert.deepEqual((await page.locator(visible).evaluateAll(nodes=>nodes.map(node=>node.id))).sort(),
      ['andrei-rublev-1966','solaris-1972','stalker-1979','waterloo-1970']);
    await page.getByRole('button',{name:'Clear filters',exact:true}).click();
    await page.locator('[data-era-link="1966-1975"]').click();
    assert.equal(await page.locator(visible).count(),55);
    await page.locator('#genre').selectOption('Science fiction');
    assert.equal(await page.locator(visible).count(),films.filter(f=>f.era==='1966-1975'&&f.category==='Science fiction').length);
    await page.getByRole('button',{name:'Clear filters',exact:true}).click();
    await page.locator('#view').selectOption('picks');
    assert.equal(await page.locator(visible).count(),33);
    await page.getByRole('button',{name:'Clear filters',exact:true}).click();
    const box = page.locator('[data-watched="east-of-eden-1955"]');
    await box.check();
    assert.equal(await page.locator('#watched-count').textContent(),'1');
    await page.reload();
    assert(await box.isChecked());
    await page.locator('#view').selectOption('watched');
    assert.equal(await page.locator(visible).count(),1);
    await box.uncheck();
    await page.locator('#empty-state:visible').waitFor();
    assert.equal(await page.locator(visible).count(),0);
    await page.getByRole('button',{name:'Show all films',exact:true}).click();
    assert.equal(await page.locator(visible).count(),165);
    await page.locator('#film-search').fill('zzzz-no-film');
    await page.locator('#empty-state:visible').waitFor();
    await page.reload();
    assert.equal(await page.locator('#film-search').inputValue(),'zzzz-no-film');
    assert(await page.locator('#empty-state').isVisible());
    // Featured links clear filters before jumping to a film.
    await page.locator('.hero-poster-2').click();
    await page.waitForURL('**#2001-a-space-odyssey-1968');
    assert(await page.locator('[id="2001-a-space-odyssey-1968"]').isVisible());
    await page.locator('[data-year-link="1985"]').click();
    await page.waitForURL('**#year-1985');
    assert(await page.locator('#year-1985').isVisible());
    for (const size of [{width:390,height:844},{width:320,height:780},{width:768,height:1024}]) {
      await page.setViewportSize(size);
      await page.goto(base+'/film/richard');
      await page.locator('#film-filters:visible').waitFor();
      await width(page);
      await page.screenshot({path:artifacts+`/films-${size.width}.png`});
      await collectionScreenshot(page, `collection-${size.width}.png`);
      await width(page);
    }
    // Long co-production and multilingual labels must wrap on narrow phones.
    await page.setViewportSize({width:320,height:900});
    for (const id of ['superman-1978','shoah-1985']) {
      await page.evaluate(id=>document.getElementById(id).scrollIntoView({block:'start',behavior:'instant'}),id);
      await page.locator(`[id="${id}"] img`).evaluate(img=>img.decode());
      await width(page);
      assert(await page.locator(`[id="${id}"] .film-origin`).evaluate(el=>el.scrollWidth<=el.clientWidth));
      await page.screenshot({path:artifacts+`/origin-${id}-mobile.png`});
    }
    // This page remains a complete, navigable film guide without JavaScript.
    const nojs = await browser.newContext({javaScriptEnabled:false,viewport:{width:390,height:844}});
    await routes(nojs);
    const fallback = await nojs.newPage();
    await fallback.goto(base+'/film/richard');
    assert.equal(await fallback.locator(visible).count(),165);
    assert.equal(await fallback.locator('.film-origin').count(),165);
    assert.equal(await fallback.locator('.watched-control:visible').count(),0);
    await width(fallback);
    await fallback.getByRole('link',{name:'1985',exact:true}).click();
    await fallback.waitForURL('**#year-1985');
    await nojs.close();
    // Browser privacy settings must leave search and the temporary checklist usable.
    const blocked = await browser.newContext({viewport:{width:390,height:844}});
    await routes(blocked);
    await blocked.addInitScript(() => Object.defineProperty(window,'localStorage',{get(){throw new Error('Storage unavailable');}}));
    const privatePage = await blocked.newPage();
    privatePage.on('pageerror', e=>errors.push(e.message));
    await privatePage.goto(base+'/film/richard');
    await privatePage.locator('#storage-notice:visible').waitFor();
    await privatePage.locator('[data-watched="east-of-eden-1955"]').check();
    assert.equal(await privatePage.locator('#watched-count').textContent(),'1');
    await blocked.close();
    // Films is reachable from each established collection without overflowing navigation.
    for (const [path,name] of [['/','paintings'],['/photography/','photography'],['/music','music'],['/music/practice','practice']]) {
      await page.setViewportSize({width:390,height:844});
      await page.goto(base+path);
      const menu = page.locator('#menu-btn');
      if (await menu.count()) {
        await menu.click();
        await page.locator('#topnav').evaluate(async nav => Promise.all(nav.getAnimations().map(animation => animation.finished)));
      }
      assert(await page.getByRole('link',{name:/Films/,exact:false}).first().isVisible());
      await width(page);
      await page.screenshot({path:artifacts+`/navigation-${name}-mobile.png`});
    }
    assert.deepEqual(errors,[]);
    console.log('Passed: actual Gallery Host routing; all 165 posters decode; 31 years and 33 picks; search; combined era/genre filters; watched persistence; empty state; URL state; featured/year anchors; keyboard menu; 320/390/768/1440 layouts; no-JS navigation; blocked-storage fallback.');
    console.log('Screenshots: '+artifacts);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});

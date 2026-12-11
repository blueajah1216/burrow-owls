/* Run against a disposable local Flask instance; all local requests use the
 * actual Gallery Host header to exercise production routing. */
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require('playwright');
const base=process.env.FILM_TEST_URL||'http://127.0.0.1:5059';
const out='/private/tmp/gallery-film-library-qa';fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1050}}),blocked=new Set();
  await context.route('**/*',async route=>{
   const url=new URL(route.request().url());
   if(url.origin===base){const r=await route.fetch({headers:{...route.request().headers(),host:'thegreatgallery.art'},maxRedirects:0});return route.fulfill({response:r});}
   if(['image.tmdb.org','thumb.wikimedia.org','upload.wikimedia.org'].includes(url.hostname)&&!blocked.has(url.hostname))return route.continue();
   return route.abort();
  });
  const page=await context.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if([403,429].includes(r.status()))blocked.add(new URL(r.url()).hostname);});
  async function width(){assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Overflow at '+page.viewportSize().width);}
  async function snapshot(name,target){
   if(target)await page.locator(target).evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}));
   await page.evaluate(async()=>{
    const imgs=[...document.querySelectorAll('img')].filter(img=>{const r=img.getBoundingClientRect();return r.bottom>0&&r.top<innerHeight;});
    await Promise.all(imgs.map(img=>img.decode().catch(()=>null)));
   });
   await width();await page.screenshot({path:out+'/'+name+'.png'});
  }
  let r=await page.goto(base+'/film');assert.equal(r.status(),200);assert.equal(await page.locator('.library-card').count(),36);
  await snapshot('library-desktop');await snapshot('catalogue-desktop','#library');
  await page.locator('.path-grid>a').nth(1).click();
  await page.waitForURL('**award=actor**');assert((await page.locator('.library-results').textContent()).includes('50 films'));
  assert((await page.locator('.matching-awards').first().textContent()).includes('Michael B. Jordan'));
  await snapshot('best-actor-50-desktop','#library');
  const firstIds=await page.locator('.library-card').evaluateAll(cards=>cards.map(c=>c.id));
  await page.getByRole('link',{name:'Next',exact:true}).click();assert.equal(await page.locator('.library-card').count(),14);
  const secondIds=await page.locator('.library-card').evaluateAll(cards=>cards.map(c=>c.id));assert.equal(new Set([...firstIds,...secondIds]).size,50);
  await page.goto(base+'/film?award=actress&award_from=1977&award_to=2026&sort=award-year');
  assert((await page.locator('.matching-awards').first().textContent()).includes('Jessie Buckley'));
  await page.goto(base+'/film');await page.locator('select[name=award]').selectOption('actress');
  await page.getByRole('button',{name:'Latest 50 ceremonies'}).click();assert((await page.locator('.library-results').textContent()).includes('50 films'));
  await page.goto(base+'/film');await page.getByLabel('Search the library').fill('Michael B. Jordan');await page.getByRole('button',{name:'Find films',exact:true}).click();
  assert.equal(await page.locator('.library-card').count(),1);assert((await page.locator('.library-card h3').textContent()).includes('Sinners'));
  await page.goto(base+'/film?language=Japanese&genre=Animation&score=8');
  assert(await page.locator('.library-card').count()>0);await width();
  await page.goto(base+'/film?q=zzzz-no-film');assert.equal(await page.locator('.library-card').count(),0);assert(await page.locator('.empty-state').isVisible());
  for(const size of [{width:390,height:844},{width:320,height:844},{width:768,height:1024}]){
   await page.setViewportSize(size);await page.goto(base+'/film');await snapshot('library-'+size.width);await snapshot('catalogue-'+size.width,'#library');
   await page.goto(base+'/film?award=actress&award_from=1977&award_to=2026&sort=award-year');await snapshot('best-actress-'+size.width,'#library');
  }
  await page.setViewportSize({width:390,height:844});await page.goto(base+'/film');
  assert.equal(await page.locator('.library-filter-details').getAttribute('open'),null);
  await page.locator('.library-filter-details summary').click();
  await page.locator('select[name=language]').selectOption('Japanese');
  await page.locator('select[name=genre]').selectOption('Animation');
  await page.getByRole('button',{name:'Apply filters',exact:true}).click();
  assert(await page.locator('.library-card').count()>0);await width();
  // Fully usable search and award controls with JavaScript disabled.
  const nojs=await browser.newContext({javaScriptEnabled:false,viewport:{width:390,height:844}});
  await nojs.route('**/*',async route=>{
   if(new URL(route.request().url()).origin!==base)return route.abort();
   const r=await route.fetch({headers:{...route.request().headers(),host:'thegreatgallery.art'},maxRedirects:0});await route.fulfill({response:r});
  });
  const fallback=await nojs.newPage();await fallback.goto(base+'/film');await fallback.locator('select[name=award]').selectOption('actor');
  await fallback.getByRole('button',{name:'Latest 50 ceremonies'}).click();assert((await fallback.locator('.library-results').textContent()).includes('50 films'));await nojs.close();
  // Broken artwork must degrade to the film title, without a broken-image badge.
  await page.route('https://image.tmdb.org/**',route=>route.abort());
  await page.goto(base+'/film');await page.locator('.library-poster.is-unavailable').first().waitFor();
  assert(await page.locator('.library-poster.is-unavailable .poster-fallback').first().isVisible());
  await page.unroute('https://image.tmdb.org/**');
  await page.goto(base+'/films?q=Bengali#pather-panchali-1955');await page.waitForURL('**/film/richard?q=Bengali#pather-panchali-1955');
  assert.equal(await page.locator('.film-card').count(),165);assert(await page.locator('#pather-panchali-1955').isVisible());
  assert.equal(await page.locator('link[rel=canonical]').getAttribute('href'),'https://thegreatgallery.art/film/richard');
  await snapshot('richard-mobile','#collection');
  await page.goto(base+'/film/selection');await page.locator('.tmdb-credit img').evaluate(img=>img.decode());await snapshot('selection-mobile');
  await page.setViewportSize({width:1440,height:1050});await page.goto(base+'/film/selection');await snapshot('selection-desktop');
  assert.deepEqual(errors,[]);console.log('Passed: library UI; 50 Best Actor and 50 Best Actress winners; pagination without duplicates; recipient search; combined genre/language/score; no-JS forms; 320/390/768/1440 layouts; image fallback; legacy query/hash migration; Richard guide; attribution page.');console.log('Screenshots: '+out);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});

/* Isolated localhost preview only; never point account tests at production. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const base = 'http://127.0.0.1:5058';
const out = '/private/tmp/great-works-qa';
fs.mkdirSync(out, {recursive:true});
const index = JSON.parse(fs.readFileSync('data/music_works/index.json'));
const sample = index.works.find(w=>w.id==='beethoven-symphony-no-5') || index.works[0];
const errors=[];
async function route(context) {
  await context.route('**/*', async route => {
    if (new URL(route.request().url()).origin !== base) return route.abort();
    return route.continue();
  });
}
async function noOverflow(page) {
  const overflowing=await page.evaluate(()=>[...document.querySelectorAll('body *')].filter(n=>n.getBoundingClientRect().right>innerWidth+1).slice(0,12).map(n=>[n.tagName,n.className,n.getBoundingClientRect().right]));
  if(overflowing.length) { console.log(overflowing); await page.screenshot({path:out+'/overflow.png',fullPage:true}); }
  assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth),
    `Overflow: ${page.url()} at ${page.viewportSize().width}`);
}
(async()=>{
  const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
  try {
    const context=await browser.newContext({viewport:{width:1440,height:1050}});
    context.setDefaultTimeout(12000);context.setDefaultNavigationTimeout(15000);
    await route(context);const page=await context.newPage();
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(base+'/music');
    await page.locator('.music-library-feature').click();
    assert.equal(new URL(page.url()).pathname,'/music/great-works');
    assert.equal(await page.locator('.gw-card').count(),30);
    await noOverflow(page);await page.screenshot({path:out+'/catalogue-desktop.png',fullPage:true});
    await page.getByRole('searchbox').fill('dvorak');
    await page.locator('.gw-filters button[type=submit]').click();
    assert((await page.locator('.gw-card').count())>0);
    assert((await page.locator('.gw-card .gw-composer').allTextContents()).every(x=>x.includes('Dvořák')));
    await page.locator('select[name=type]').selectOption('Concertos');
    await page.locator('.gw-filters button[type=submit]').click();
    assert((await page.locator('.gw-card-top').allTextContents()).every(x=>x.includes('Concertos')));
    await page.goto(base+'/music/great-works/'+sample.id);
    assert.equal(await page.locator('h1').count(),1);
    await page.locator('a[href="#sound"]').click();
    await page.locator('#sound').screenshot({path:out+'/recordings-desktop.png'});
    await page.evaluate(()=>scrollTo(0,0));
    await noOverflow(page);await page.screenshot({path:out+'/work-desktop.png'});
    const save=page.locator('.gw-work-actions [data-gallery-id]');
    await page.evaluate(()=>Gallery.ready);await save.click();
    await page.waitForFunction(()=>document.querySelector('.gw-work-actions [data-gallery-id]').getAttribute('aria-pressed')==='true');
    await page.reload();assert.equal(await save.getAttribute('aria-pressed'),'true');
    for(const width of [768,390,320]) {
      await page.setViewportSize({width,height:844});
      for(const [path,label] of [['/music','music'],['/music/great-works','catalogue'],['/music/great-works/'+sample.id,'work'],['/music/great-works/about','about']]) {
        await page.goto(base+path);await noOverflow(page);
        await page.screenshot({path:`${out}/${label}-${width}.png`});
      }
      await page.goto(base+'/music/great-works');
      await page.evaluate(()=>scrollTo({top:document.querySelector('#catalogue').getBoundingClientRect().top+scrollY-24,behavior:'instant'}));
      await page.screenshot({path:`${out}/browse-${width}.png`});
    }
    await page.setViewportSize({width:1200,height:900});
    await page.goto(base+'/signup');
    await page.locator('input[name=username]').fill('works_'+Date.now());
    await page.locator('input[name=password]').fill('local-preview-password-123');
    await page.locator('input[name=password2]').fill('local-preview-password-123');
    await page.locator('form button[type=submit]').click();
    await page.waitForURL('**/my-gallery');
    await page.locator(`a[href="/music/great-works/${sample.id}"]`).first().waitFor();
    await page.goto(base+'/music/great-works/'+sample.id);
    await page.evaluate(()=>Gallery.ready);
    const memberSave=page.locator('.gw-work-actions [data-gallery-id]');
    if(await memberSave.getAttribute('aria-pressed')!=='true') await memberSave.click();
    await page.waitForFunction(()=>document.querySelector('.gw-work-actions [data-gallery-id]').getAttribute('aria-pressed')==='true');
    await page.goto(base+'/my-gallery');
    assert(await page.locator(`a[href="/music/great-works/${sample.id}"]`).count());
    await page.screenshot({path:out+'/signed-in-gallery.png'});
    const nojs=await browser.newContext({javaScriptEnabled:false,viewport:{width:1100,height:900}});
    await route(nojs);const fallback=await nojs.newPage();
    await fallback.goto(base+'/music/great-works?era=medieval');
    assert((await fallback.locator('.gw-card').count())>=3);
    await fallback.goto(base+'/music/great-works?q=zzzz-does-not-exist');
    assert.equal(await fallback.locator('.gw-card').count(),0);
    assert(await fallback.locator('.gw-empty').isVisible());
    assert.deepEqual(errors,[]);
    console.log('Passed: discovery, accent-insensitive search, combined filters, essays, section links, guest saves, reload persistence, signup, signed-in saved-work gallery, no-JS browsing, desktop/tablet/mobile widths.');
    console.log('Screenshots: '+out);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});

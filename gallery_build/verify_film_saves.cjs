/* Disposable local database only. Chrome resolves the Gallery hostname to loopback,
 * including native redirects, so every request exercises the real Host middleware. */
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require('playwright');
const base='http://thegreatgallery.art:5059',out='/private/tmp/gallery-film-saves-qa';fs.mkdirSync(out,{recursive:true});
const library=JSON.parse(fs.readFileSync('data/films/library.json')).films;
const east=library.find(f=>f.richard_id==='east-of-eden-1955'),godfather=library.find(f=>f.richard_id==='the-godfather-1972');
const painting=JSON.parse(fs.readFileSync('data/fineart/gallery.json')).paintings.find(p=>!p.n).id;
const photo=JSON.parse(fs.readFileSync('data/photo/gallery.json')).photos.find(p=>!p.n).id;
const user='fq_'+Date.now(),password='Local-film-gallery-123';
async function routing(context){await context.route('**/*',async route=>{
 if(new URL(route.request().url()).origin!==base)return route.abort();
 return route.continue();
});}
const save=id=>`[data-gallery-kind="film"][data-gallery-id="${id}"]`;
async function ready(page){try{await page.waitForFunction(()=>window.Gallery);await page.evaluate(()=>Gallery.ready);}catch(error){await page.screenshot({path:out+'/failure.png',fullPage:true});fs.writeFileSync(out+'/failure.html',await page.content());console.error('Failure at',page.url());throw error;}}
async function state(page,id,on){await page.waitForFunction(([id,on])=>Gallery.has('film',id)===on,[id,on]);assert.equal(await page.locator(save(id)).getAttribute('aria-pressed'),String(on));}
async function width(page){assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Overflow '+page.url()+' '+page.viewportSize().width);}
async function shot(page,name,target){if(target)await page.locator(target).first().evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}));await page.evaluate(async()=>Promise.all([...document.querySelectorAll('img')].filter(img=>{const r=img.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0;}).map(img=>img.decode().catch(()=>null))));await width(page);await page.screenshot({path:out+'/'+name+'.png'});}
async function signup(page,name){await page.goto(base+'/signup');await page.getByLabel('Your name').fill('A Film Lover');await page.getByLabel('Username').fill(name);await page.locator('input[name=password]').fill(password);await page.getByLabel('Password again',{exact:true}).fill(password);await page.locator('.gg-auth-card button[type=submit]').click();await page.waitForURL(base+'/my-gallery',{waitUntil:'domcontentloaded'});await page.waitForLoadState('networkidle');await ready(page);}
async function login(page){await page.goto(base+'/login');await page.getByLabel('Username').fill(user);await page.locator('input[name=password]').fill(password);await page.locator('.gg-auth-card button[type=submit]').click();await page.waitForURL(base+'/my-gallery',{waitUntil:'domcontentloaded'});await page.waitForLoadState('networkidle');await ready(page);}
(async()=>{const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--host-resolver-rules=MAP thegreatgallery.art 127.0.0.1','--no-proxy-server']});try{
 const errors=[],context=await browser.newContext({viewport:{width:1440,height:1050}});await routing(context);const page=await context.newPage();page.on('pageerror',e=>{errors.push(e.message);console.error('Page error:',e.message);});page.on('response',r=>{if(r.url().startsWith(base)&&r.status()>=400)console.error('HTTP',r.status(),r.url());});
 await page.goto(base+'/film');await ready(page);assert.equal(await page.locator('[data-gallery-kind=film]').count(),36);
 await page.goto(base+'/film/p/'+east.id);await ready(page);await page.locator(save(east.id)).click();await state(page,east.id,true);
 assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('film_favs'))),[east.id]);
 await page.goto(base+'/film/richard#east-of-eden-1955');await ready(page);assert.equal(await page.locator('[data-gallery-kind=film]').count(),165);await state(page,east.id,true);
 assert.equal(await page.locator('[data-watched="east-of-eden-1955"]').isChecked(),false);
 await page.locator('[data-watched="east-of-eden-1955"]').check();assert(await page.evaluate(id=>Gallery.has('film',id),east.id));
 await signup(page,user);await page.locator('[data-saved-kind="film"]').waitFor();
 assert.equal(await page.locator('.gg-item').count(),1);
 const api=await page.evaluate(()=>fetch('/api/gallery').then(r=>r.json()));assert.deepEqual(api.ids.film,[east.id]);
 await page.goto(base+'/film/p/'+east.id);await ready(page);
 await page.evaluate(async({painting,photo})=>{await Gallery.set('painting',painting,true);await Gallery.set('photo',photo,true);await Gallery.set('music','bach-1',true);},{painting,photo});
 await page.goto(base+'/my-gallery');assert.equal(await page.locator('.gg-item').count(),4);
 await page.getByRole('link',{name:/^Films 1$/}).click();assert.equal(await page.locator('.gg-item').count(),1);
 await page.getByRole('searchbox').fill('Eden');await page.getByRole('button',{name:'Find',exact:true}).click();assert.equal(await page.locator('.gg-item').count(),1);
 await page.locator('.gg-item-art').click();await page.waitForURL('**/film/p/'+east.id+'#'+east.id);await ready(page);await state(page,east.id,true);
 await shot(page,'film-save-desktop','.library-card');
 const device=await browser.newContext({viewport:{width:390,height:844}});await routing(device);const remote=await device.newPage();remote.on('pageerror',e=>errors.push(e.message));await login(remote);
 assert.equal(await remote.locator('[data-saved-kind=film]').count(),1);
 await page.goto(base+'/film/p/'+godfather.id);await ready(page);await page.locator(save(godfather.id)).click();await state(page,godfather.id,true);
 await page.goto(base+'/my-gallery?kind=film');assert.equal(await page.locator('.gg-item').count(),2);await shot(page,'saved-films-desktop','.gg-heading-row');
 await remote.goto(base+'/my-gallery?kind=film');assert.equal(await remote.locator('.gg-item').count(),2);
 for(const w of [390,320,768]){await page.setViewportSize({width:w,height:900});await page.goto(base+'/my-gallery?kind=film');await shot(page,'saved-films-'+w);await page.goto(base+'/film/p/'+east.id);await ready(page);await shot(page,'film-save-'+w,'.library-card');}
 await page.setViewportSize({width:390,height:900});await page.goto(base+'/film/richard#east-of-eden-1955');await ready(page);await shot(page,'richard-save-mobile','#east-of-eden-1955');
 // A removal on a second device must not be resurrected by a stale local cache.
 await remote.locator(`[data-saved-id="${east.id}"] .gg-save`).click();await remote.waitForFunction(id=>!document.querySelector(`[data-saved-id="${id}"]`),east.id);
 await page.goto(base+'/film/p/'+east.id);await ready(page);await state(page,east.id,false);
 // A failed request leaves state unchanged; retry succeeds without duplicates.
 await page.route('**/api/gallery',route=>route.fulfill({status:503,body:'unavailable'}));await page.locator(save(east.id)).click();await page.getByRole('button',{name:'Try again',exact:true}).waitFor();await state(page,east.id,false);
 await page.unroute('**/api/gallery');await page.getByRole('button',{name:'Try again',exact:true}).click();await state(page,east.id,true);
 // Real server-backed save/remove forms work without JavaScript.
 const nojs=await browser.newContext({javaScriptEnabled:false,storageState:await context.storageState()});await routing(nojs);const fallback=await nojs.newPage();await fallback.goto(base+'/film/p/'+godfather.id);await fallback.locator(save(godfather.id)).click();assert.equal(await fallback.locator(save(godfather.id)).getAttribute('aria-pressed'),'false');await fallback.locator(save(godfather.id)).click();assert.equal(await fallback.locator(save(godfather.id)).getAttribute('aria-pressed'),'true');await nojs.close();
 await page.goto(base+'/my-gallery?kind=film');assert.equal(await page.locator('.gg-item').count(),2);
 await page.goto(base+'/account');await page.getByRole('button',{name:'Log out',exact:true}).click();await page.waitForURL(base+'/');assert.equal(await page.evaluate(()=>localStorage.getItem('film_favs')),null);
 await signup(page,user+'_other');assert.equal(await page.locator('.gg-item').count(),0);assert.equal(await page.locator('.gg-discover a').count(),4);await width(page);
 await page.goto(base+'/film/p/'+east.id);await ready(page);await state(page,east.id,false);
 assert.deepEqual(errors,[]);console.log('Passed: save buttons on library and all 165 guide films; shared IDs; guest storage and signup import; mixed gallery and Films tab/search; stable movie links; refresh persistence; second-device removal; failure/retry; no-JS forms; logout/account isolation; independent watched checklist; desktop/320/390/768 layouts.');console.log('Screenshots: '+out);
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1});

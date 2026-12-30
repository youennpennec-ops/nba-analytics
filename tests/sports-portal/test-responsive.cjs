/* Real Chromium browser test of the portal, iframe and actual imported archive.
   Replay the last published schedule before its first match, not a live forecast. */
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=process.cwd();
const schedule=JSON.parse(fs.readFileSync('data/games.json'));
const times=schedule.games.map(g=>Date.parse(g.date_utc)).filter(Number.isFinite);
assert(times.length,'NBA schedule empty');
const replay=Math.min(...times)-60*1000;
const archive=JSON.parse(fs.readFileSync('data/nba_h2h_archive.json'));
const base='https://youennpennec-ops.github.io/nba-analytics/';
const artifact=path.join(root,'responsive-artifacts');fs.mkdirSync(artifact,{recursive:true});
(async()=>{
 const browser=await chromium.launch({headless:true});
 try {
 for(const [name,opts] of [['pc',{viewport:{width:1440,height:950}}],['mobile',{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:1}]]){
  const ctx=await browser.newContext(opts);const errors=[];
  await ctx.addInitScript(({time})=>{const Native=Date;window.Date=class extends Native{constructor(...a){super(...(a.length?a:[time]))}static now(){return time}}},{time:replay});
  await ctx.route(base+'**',async route=>{
   const url=new URL(route.request().url());let relative=decodeURIComponent(url.pathname.slice('/nba-analytics/'.length));
   if(!relative||relative.endsWith('/'))relative+='index.html';
   const f=path.resolve(root,relative);
   if(!f.startsWith(root+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile())return route.fulfill({status:404,body:'Not found'});
   const mime=f.endsWith('.html')?'text/html; charset=utf-8':f.endsWith('.json')?'application/json':f.endsWith('.js')?'application/javascript':undefined;
   await route.fulfill({path:f,...(mime?{contentType:mime}:{})});
  });
  const page=await ctx.newPage();page.on('pageerror',e=>errors.push(String(e)));
  await page.goto(base+'data/sports/#nba',{waitUntil:'domcontentloaded'});
  await page.locator('#rankSource').filter({hasText:'Archives H2H :'}).waitFor({timeout:90000});
  const text=await page.locator('#rankSource').innerText();
  assert(text.includes(String(Object.keys(archive.players).length)),name+' archive count not rendered');
  const cells=page.locator('.h2h-cell');await cells.first().waitFor({state:'visible',timeout:45000});
  const all=await cells.allTextContents();
  assert(all.some(t=>t.includes('Multi-saisons')||t.includes('Archive partielle')),name+' no real archive cell');
  const cell=cells.filter({hasText:/\d+\/\d+.*(?:Multi-saisons|Archive partielle)/}).first();
  const row=cell.locator('..');const btn=row.locator('.rank-player');
  await btn.click();
  const details=page.locator('.h2h-games');await details.waitFor({state:'visible'});
  const dates=await details.locator('.h2h-game').count();assert(dates>0&&dates<=10,name+' invalid matchup detail game count');
  const layout=await page.evaluate(()=>({view:innerWidth,body:document.documentElement.scrollWidth,cell:document.querySelector('.h2h-cell')?.getBoundingClientRect().width,mode:getComputedStyle(document.querySelector('.rank-row')).display}));
  assert(layout.body<=layout.view+4,name+' page horizontal overflow '+JSON.stringify(layout));
  assert(layout.cell>0,name+' matchup cell collapsed');
  if(name==='mobile')assert(layout.mode==='grid',name+' responsive cards not enabled');
  await page.screenshot({path:path.join(artifact,name+'-classement.png'),fullPage:false});
  await btn.click();
  await page.locator('nav [data-view="admin"]').click();
  await page.getByText('NBA – Historique adversaires multi-saisons',{exact:true}).waitFor({state:'visible'});
  await page.locator('nav [data-view="nba"]').click();
  await cells.first().waitFor({state:'visible'});
  assert.equal(errors.length,0,name+' JavaScript errors: '+errors.join('; '));
  console.log('PASS',name,text,dates+' matchup rows',JSON.stringify(layout));await ctx.close();
 }
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});

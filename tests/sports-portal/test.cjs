const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const path=require('node:path');
const html=fs.readFileSync(process.env.PORTAL_HTML||[path.join(__dirname,'index.html'),path.join(__dirname,'../../data/sports/index.html')].find(fs.existsSync),'utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const fixtures=process.env.SPORTS_FIXTURES;
const frozen=fixtures?null:JSON.parse(fs.readFileSync(__dirname+'/fixtures.json','utf8'));
class Element{constructor(tag='div'){this.tag=tag;this.children=[];this.attrs={};this.textContent='';this.value='';this.hidden=false;this.disabled=false;this.dataset={};this.classList={toggle(){}}}append(...e){this.children.push(...e)}replaceChildren(...e){this.children=e}setAttribute(k,v){this.attrs[k]=v}getAttribute(k){return this.attrs[k]??this[k]??null}addEventListener(k,v){this[k]=v}}
const els={};for(const m of html.matchAll(/\bid="([^"]+)"/g)){assert(!els[m[1]],'duplicate id');els[m[1]]=new Element()}
const nav=['overview','nba','el','football'].map(view=>Object.assign(new Element('button'),{dataset:{view}}));
const filters=['all','nba','el','football'].map(filter=>Object.assign(new Element('button'),{dataset:{filter}}));
const document={getElementById:id=>{assert(els[id],'Missing element '+id);return els[id]},querySelectorAll:s=>s.includes('filter')?filters:nav,createElement:t=>new Element(t),body:new Element('body')};
let broken=false;const location={hash:'#overview'};
const context=vm.createContext({document,location,addEventListener(){},Intl,Date,AbortController,setTimeout,clearTimeout,console,fetch:async url=>{let path=new URL(url).pathname.slice(1);if(broken&&path==='soccer-analytics/data/games.json')return{ok:false,status:503};const key=path.replaceAll('/','_');const data=fixtures?JSON.parse(fs.readFileSync(fixtures+'/'+key)):frozen[key];return{ok:true,json:async()=>data,headers:{get:()=> 'Tue, 29 Dec 2026 23:35:37 GMT'}}}});
const evalJS=s=>vm.runInContext(s,context);
const idle=async()=>{for(let i=0;i<100;i++){if(!evalJS('loading'))return;await new Promise(r=>setTimeout(r,10))}throw Error('Refresh did not complete')};
(async()=>{
 evalJS(script);await idle();assert.match(els.refreshState.textContent,/Actualisé/);
 els.date.value='2026-12-30';evalJS('render()');
 assert.equal(els.nbaCount.textContent,'9');
 assert.equal(els.elCount.textContent,'0');
 evalJS("filter='nba';render()");assert.equal(els.schedule.children.length,9);
 evalJS('changeDate(-1)');assert.equal(els.date.value,'2026-12-29');assert.equal(els.elCount.textContent,'4');
 evalJS("filter='el';render()");assert.equal(els.schedule.children.length,4);
 evalJS("view('el')");assert.equal(els.appFrame.src,'https://youennpennec-ops.github.io/nba-analytics/?elPage=radar');assert.equal(els.workspace.hidden,false);
 evalJS("view('football')");assert.equal(els.appFrame.src,'https://youennpennec-ops.github.io/soccer-analytics/');
 evalJS("view('nba')");assert.equal(els.appFrame.src,'https://youennpennec-ops.github.io/nba-analytics/');
 evalJS("view('overview')");assert.equal(els.workspace.hidden,true);
 broken=true;await evalJS('refresh()');assert.equal(els.footballCount.textContent,'—');assert.equal(els.refreshState.textContent,'Données partielles');assert.match(els.coverage.textContent,/football indisponible/);
 broken=false;await evalJS('refresh()');assert.match(els.refreshState.textContent,/Actualisé/);
 assert.equal(els.footballCount.textContent,String(evalJS("normalize().filter(g=>g.sport==='football'&&dayOf(g.time)==='2026-12-29').length")));
 console.log('PASS: actual snapshots, 9 NBA, 4 EL, date/filter, three navigation targets, error isolation, refresh recovery, football count, all referenced DOM ids.');
})().catch(e=>{console.error(e);process.exit(1)});

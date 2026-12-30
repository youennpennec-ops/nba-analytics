/* Opt-in bridge for YoupiStats. The original interface is untouched without ?youpi. */
(function(){
'use strict';
const q=new URLSearchParams(location.search),mode=q.get('youpi');
if(!['ranking','detail'].includes(mode))return;
const channel='youpi-ranking-v1',origin=location.origin;
const time=v=>new Intl.DateTimeFormat('fr-FR',{timeZone:'Europe/Paris',hour:'2-digit',minute:'2-digit'}).format(new Date(v));
function common(values,line,plus,binary,ranking){
 const sample=values.slice(0,10).filter(Number.isFinite),threshold=spotWinningThreshold(line,plus);
 return {score:ranking.score,extended:{hits:ranking.extended.hits,n:ranking.extended.n},threshold:binary?null:threshold,at:binary?null:{hits:sample.filter(v=>v===threshold).length,n:sample.length}};
}
function matchup(values,line,plus){
 const measured=values.filter(Number.isFinite),n=measured.length;
 return {n,hits:measured.filter(v=>plus?v>line:v<line).length,mean:n?measured.reduce((sum,v)=>sum+v,0)/n:null};
}
let archive=null, archiveLoading=false;
async function loadNBAArchive(){
 if(archiveLoading||typeof fetch!=="function")return;
 archiveLoading=true;
 try{
  const res=await fetch("data/nba_h2h_archive.json",{cache:"no-cache"});
  if(!res.ok)throw Error("Archive unavailable");
  const d=await res.json();
  if(d.schema!==1||d.scope!=="regular-season"||!d.players||typeof d.players!=="object")throw Error("Archive invalid");
  archive=d;
 }catch(e){/* Existing season history remains available even if the archive is missing. */}
 finally{archiveLoading=false}
}
function archiveValue(r,key){
 const [p,b,a,t]=r.slice(2,6);
 const v={PTS:p,REB:b,AST:a,"3PM":t,PR:p+b,PA:p+a,RA:b+a,PRA:p+b+a};
 return [p,b,a,t].every(Number.isFinite)?v[key]??null:null;
}
function nbaMatchup(x){
 const pid=String(x.pid),opp=String(x.opp?.id),a=archive?.players?.[pid],cutoff=Math.min(Date.now(),Date.parse(x.g.date_utc)),by=new Map();
 const insert=(date,value)=>{const t=Date.parse(date);if(Number.isFinite(t)&&t<cutoff&&Number.isFinite(value))by.set(new Date(t).toISOString().slice(0,10),{date:new Date(t).toISOString(),value})};
 for(const r of a?.opponents?.[opp]||[])if(Array.isArray(r))insert(r[1],archiveValue(r,x.key));
 // Live season values take precedence. Both sources use UTC dates and NBA plays at most once per player per day.
 for(const r of x.rows)if(String(r.opp)===opp)insert(r.date,playerValue(r.player,x.key));
 const games=[...by.values()].sort((a,b)=>Date.parse(b.date)-Date.parse(a.date)).slice(0,10);
 return {...matchup(games.map(r=>r.value),x.line,x.plus),games,source:a?(archive.failed?.[pid]?"partial":"archive"):"season-only",years:a?.years??[],asOf:a?archive.updated_at:null};
}
function nbaRows(){
 return uItems.filter(x=>Date.parse(x.g.date_utc)>Date.now()).map(x=>{
  const values=x.rows.map(r=>playerValue(r.player,x.key)),rank=spotMarginRanking(values,x.line,x.plus),a=availState(availNBA(x));
  return {id:x.id,name:x.name,match:x.g.away.abbreviation+' – '+x.g.home.abbreviation,start:x.g.date_utc,time:time(x.g.date_utc),key:x.key,label:spotStats[x.key],line:x.line,plus:x.plus,odds:x.odds[0]??null,l5:uMeasure(x.rows.slice(0,5),x.key,x.line,x.plus),l10:uMeasure(x.rows.slice(0,10),x.key,x.line,x.plus),...common(values,x.line,x.plus,false,rank),h2h:nbaMatchup(x),status:a.kind,statusLabel:a.label,context:x.index.value,minutes:minuteSummary(minuteNBA(x)),role:spotFiveLabel(availNBA(x),spotNBAProjection(x.team.id,x.pid))};
 });
}
function elRows(){
 const d=elCrossData;if(!d)return [];
 return d.matches.filter(m=>Date.parse(m.time)>Date.now()).flatMap(m=>m.rows.map(r=>{
  const x={...r,match:m.match.join(' – '),time:m.time,contextAvailability:elContextAvailability(r,d)},plus=r.direction==='over',binary=elCrossBinary(r),values=r.l20_values?.length?r.l20_values:r.values,rank=spotMarginRanking(values,r.line,plus,binary),a=availState(availEL(x,d));
  return {id:[m.time,x.match,r.player,r.market,r.line,r.direction].join('|'),name:r.player,match:x.match,start:m.time,time:time(m.time),key:elCrossKey[r.market]||r.market,label:elCrossLabels[r.market]||r.market,line:r.line,plus,binary,odds:r.odds,l5:elCrossMeasure(r,5,''),l10:elCrossMeasure(r,10,''),...common(r.values,r.line,plus,binary,rank),h2h:Array.isArray(r.h2h)?matchup(r.h2h,r.line,plus):null,status:a.kind,statusLabel:a.label,context:elCrossIndex(x).value,minutes:minuteSummary(minuteEL(r)),role:spotFiveLabel(availEL(x,d))};
 }));
}
const started=Date.now();
function snapshots(){
 const nbaError=/échouée/i.test(document.getElementById('uStatus').textContent||'');
 const nbaState=radarBusy||!uReady&&Date.now()-started<35000&&!nbaError?'loading':(!uReady||!radarOdds||nbaError?'error':'ready');
 const elState=elCrossBusy||!elCrossData&&!elCrossError&&Date.now()-started<35000?'loading':elCrossError||!elCrossData?'error':'ready';
 return {nba:{state:nbaState,asOf:radarOdds?.updated_at??null,h2hCoverage:archive?{players:Object.keys(archive.players).length,total:archive.active_total??null,partial:Object.keys(archive.failed||{}).length}:null,rows:nbaState==='ready'?nbaRows():[],warning:nbaError?'Dernière actualisation du radar échouée.':!radarOdds&&nbaState==='error'?'Cotes NBA indisponibles.':null},el:{state:elState,asOf:elCrossData?.as_of??null,date:elCrossData?.date_fr??null,rows:elState==='ready'?elRows():[],warning:elCrossError||null}};
}
if(mode==='ranking'){
 if(parent===window)return;
 let last='';
 const publish=()=>{try{const data=snapshots(),signature=JSON.stringify(data);if(signature!==last){last=signature;parent.postMessage({channel,type:'snapshot',data},origin)}}catch(e){parent.postMessage({channel,type:'error',message:'Le radar n’a pas pu transmettre les données.'},origin)}};
 async function refresh(){try{await loadGames();await refreshRadar();await Promise.all([elFetchCross(true),loadNBAArchive()])}finally{publish()}}
 addEventListener('message',e=>{if(e.origin!==origin||e.source!==parent||e.data?.channel!==channel)return;if(e.data.type==='refresh')refresh();if(e.data.type==='snapshot'){last='';publish()}});
 elFetchCross();loadNBAArchive().then(publish);publish();setInterval(publish,2500);return;
}
// Exact detail from the original radar in a separate tab. No data or ticket changes.
const sport=q.get('sport'),id=q.get('spot');
function open(){
 if(sport==='nba'&&uReady){
  const x=uItems.find(x=>x.id===id);if(!x)return false;
  switchLeague(false);const nav=document.querySelector('[data-page="home"]');nav?.click();uShow();
  for(const [k,v] of Object.entries({uMatch:String(x.g.id),uStat:x.key,uPeriod:'10',uSide:x.plus?'over':'under',uVenue:'',uRole:'',uContext:'',uSearch:x.name,uMin:'3',uOdds:'',uPresence:'all',uSort:'margin'})){const e=document.getElementById(k);if(e)e.value=v}
  uBand=0;uLimit=100;uRender(false);const card=[...document.querySelectorAll('[data-u-id]')].find(e=>e.dataset.uId===id);if(card){card.open=true;card.scrollIntoView({block:'start'});return true}
 }
 if(sport==='el'&&elCrossData){
  const d=elCrossData;
  for(const m of d.matches){const match=m.match.join(' – '),r=m.rows.find(r=>[m.time,match,r.player,r.market,r.line,r.direction].join('|')===id);if(!r)continue;
   switchLeague(true);elRadarMode='spots';Object.assign(elCrossFilter,{match:m.time+'|'+match,stat:r.market,period:'10',direction:r.direction,presence:'all',band:'',venue:'',context:'',min:'3',search:r.player,odds:'',sort:'margin'});elCrossLimit=100;elCrossOpened.add(id);elSetPage('radar');const card=[...document.querySelectorAll('[data-el-id]')].find(e=>e.dataset.elId===id);if(card){card.open=true;card.scrollIntoView({block:'start'});return true}
  }
 }
 return false;
}
if(sport==='el')elFetchCross();
let attempts=0;const timer=setInterval(()=>{try{if(open()||++attempts>35)clearInterval(timer)}catch(e){clearInterval(timer)}},1000);
})();

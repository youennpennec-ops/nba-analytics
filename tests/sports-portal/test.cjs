const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const local=fs.existsSync(path.join(__dirname,'index.html')),portal=local?path.join(__dirname,'index.html'):path.join(__dirname,'../../data/sports/index.html');
const html=fs.readFileSync(portal,'utf8'),fixtures=JSON.parse(fs.readFileSync(path.join(__dirname,'fixtures.json'),'utf8'));
class E{constructor(){this.children=[];this.attrs={};this.textContent='';this.value='';this.dataset={};this.classList={toggle(){}};this.hidden=false;this.style={}}append(...v){this.children.push(...v)}replaceChildren(...v){this.children=v}setAttribute(k,v){this.attrs[k]=v}getAttribute(k){return this.attrs[k]}addEventListener(k,v){this[k]=v}}
const els={};for(const m of html.matchAll(/\bid="([^"]+)"/g)){assert(!els[m[1]],'duplicate id '+m[1]);els[m[1]]=new E()}
Object.assign(els.rankRate,{value:'80'});Object.assign(els.rankMin,{value:'10'});Object.assign(els.rankDirection,{value:'over'});Object.assign(els.rankPresence,{value:'active'});
const nav=['overview','nba','el','football','calendar','admin'].map(view=>Object.assign(new E(),{dataset:{view}}));
const filters=['all','nba','el','football'].map(filter=>Object.assign(new E(),{dataset:{filter}})),tabs=['nba','el','football'].map(rankSport=>Object.assign(new E(),{dataset:{rankSport}}));
const document={getElementById:id=>{assert(els[id],'Missing '+id);return els[id]},querySelectorAll:s=>s.includes('rank-sport')?tabs:s.includes('filter')?filters:nav,createElement:()=>new E(),body:new E()};
const example=(id,score,hits,status='pending')=>({id,name:id,match:'A – B',time:'01:00',key:'PTS',label:'Points',line:9.5,threshold:10,plus:true,odds:1.6,l5:{hits:4,n:5},l10:{hits,n:10},extended:{hits:16,n:20},at:{hits:1,n:10},h2h:{hits:1,n:2,mean:11.5},score,status,statusLabel:'Test'});
let broken=false;const location={hash:'#overview'};
const context=vm.createContext({document,location,addEventListener(){},Intl,Date,AbortController,setTimeout,clearTimeout,console,URL,window:null,fetch:async url=>{let key=new URL(url).pathname.slice(1).replaceAll('/','_');if(broken&&key==='soccer-analytics_data_games.json')return{ok:false};return{ok:true,json:async()=>fixtures[key],headers:{get:()=> 'Tue, 29 Dec 2026 23:35:37 GMT'}}}});
context.window=context;context.youpiFixture={nba:{state:'ready',rows:[example('meilleur',73,9),example('second',65,8),example('absent',90,10,'out'),example('faible',75,7)]},el:{state:'ready',rows:[]},football:{state:'ready',rows:[]}};
const run=s=>vm.runInContext(s,context);const idle=async()=>{for(let i=0;i<100;i++){if(!run('loading'))return;await new Promise(r=>setTimeout(r,10))}throw Error('Refresh timeout')};
(async()=>{
run(html.match(/<script>([\s\S]*?)<\/script>/)[1]);await idle();
assert.equal(els.ranking.hidden,false);assert.equal(els.overview.hidden,true);assert.match(els.rankCount.textContent,/2 profil/);
assert.equal(run("matchingRankRows(rankData.nba.rows,{presence:'active',direction:'over',min:10,rate:80}).map(r=>r.id).join(',')"),'meilleur,second');
els.rankRate.value='90';run('renderRanking()');assert.match(els.rankCount.textContent,/1 profil/);
els.rankRate.value='80';els.rankPresence.value='all';run('renderRanking()');assert.match(els.rankCount.textContent,/3 profil/);
run("expandedId='meilleur';renderRanking()");assert.equal(els.rankingBody.children.length,4);assert.equal(els.rankingBody.children.find(tr=>tr.className==='rank-detail').children[0].colSpan,10);const first=els.rankingBody.children.find(tr=>tr.className==='rank-row');const h=first.children.find(td=>td.className==='h2h-cell');assert.equal(h.children[1].textContent,'1/2 · 50 %');assert.equal(h.children[2].textContent,'Moy. 11,5');assert.equal(h.children[3].textContent,'Échant. faible');assert.equal(run('h2hFormat({n:0,hits:0})'),'—');
run("view('el')");assert.equal(els.rankTitle.textContent,'Classement global · EuroLeague');
run("view('football')");assert.equal(els.rankTitle.textContent,'Classement global · Football');assert.equal(els.rankOdds.disabled,false);assert.equal(els.rankOdds.value,'1.25');assert.equal(els.rankDirection.value,'');
run("view('admin')");assert.equal(els.admin.hidden,false);assert.equal(els.ranking.hidden,true);assert.equal(els.overview.hidden,true);assert.equal(location.hash.replace(/#/g,''),'admin');run("view('calendar')");assert.equal(els.admin.hidden,true);assert.equal(els.overview.hidden,false);assert.equal(els.ranking.hidden,true);
els.date.value='2026-12-30';run('render()');assert.equal(els.nbaCount.textContent,'9');
run("filter='nba';render()");assert.equal(els.schedule.children.length,9);run('changeDate(-1)');assert.equal(els.elCount.textContent,'4');
broken=true;await run('refresh()');assert.equal(els.footballCount.textContent,'—');assert.match(els.coverage.textContent,/football indisponible/);
broken=false;await run('refresh()');assert.match(els.refreshState.textContent,/Actualisé/);
const enginePath=path.join(__dirname,'cross-engine.js');
if(fs.existsSync(enginePath)){
 context.engine=require(enginePath);const now=Date.parse('2026-12-30T00:00:00Z'),fixture={id:'now',status:'not_started',kickoff:'2026-12-30T20:00:00Z',competition:'en1',home:{id:'A',name:'A'},away:{id:'B',name:'B'}};
 context.fg=[fixture];context.fh={games:Array.from({length:10},(_,i)=>({id:'A'+i,status:'finished',kickoff:new Date(now-(i+1)*86400000).toISOString(),competition:'en1',home:fixture.home,away:{id:'X',name:'X'},score:'3 - 0'})).concat(Array.from({length:10},(_,i)=>({id:'B'+i,status:'finished',kickoff:new Date(now-(i+1)*86400000).toISOString(),competition:'en1',home:{id:'Y',name:'Y'},away:fixture.away,score:'3 - 0'})))};context.fn=now;
 context.fh.games.push({id:'h2h1',status:'finished',kickoff:'2026-12-10T20:00:00Z',competition:'en1',home:fixture.away,away:fixture.home,score:'1 - 4'},{id:'h2h2',status:'finished',kickoff:'2026-12-09T20:00:00Z',competition:'en1',home:fixture.home,away:fixture.away,score:'1 - 2'},{id:'future',status:'finished',kickoff:'2026-12-31T20:00:00Z',competition:'en1',home:fixture.home,away:fixture.away,score:'5 - 5'});
 context.fo={bookmaker:'Betclic',games:{now:{capturedAt:'2026-12-29T23:00:00Z',kickoff:fixture.kickoff,markets:[{canonicalMarket:'HOME_OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:1.5,odds:1.6}]},{canonicalMarket:'OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:3.5,odds:1.9},{canonicalOutcome:'UNDER',line:4.5,odds:1.4}]},{canonicalMarket:'DOUBLE_CHANCE',period:'FULL_TIME',selections:[{canonicalOutcome:'HOME_DRAW',line:null,odds:1.5}]},{canonicalMarket:'MATCH_RESULT',period:'FULL_TIME',selections:[{canonicalOutcome:'HOME',line:null,odds:1.75}]},{canonicalMarket:'BOTH_TEAMS_TO_SCORE',period:'FULL_TIME',selections:[{canonicalOutcome:'NO',line:null,odds:1.7}]},{canonicalMarket:'HOME_OVER_UNDER',period:'FIRST_HALF',selections:[{canonicalOutcome:'OVER',line:1.5,odds:9}]},{canonicalMarket:'HOME_OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:1,odds:9}]}]}}};
 const calc="makeFootballRows(engine,fg,fh,{matches:{}},fn,fo)";
 assert.ok(run(calc+".some(x=>x.key==='Buts'&&x.line===1.5&&x.name==='A'&&x.h2h.n===2&&x.h2h.hits===1&&x.h2h.mean===2.5&&x.odds===1.6)"));
 assert.ok(run(calc+".some(x=>x.key==='Buts'&&x.line===3.5&&x.name==='A – B'&&x.h2h.n===2&&x.h2h.hits===1&&x.h2h.mean===4)"));
 assert.ok(run(calc+".some(x=>x.key==='Double chance'&&x.score===100&&x.odds===1.5&&x.l10.n===10)"));
 assert.ok(run(calc+".some(x=>x.key==='Résultat'&&x.score===100)"));
 assert.ok(run(calc+".some(x=>x.key==='Les deux marquent'&&x.score===100)"));
 assert.ok(run(calc+".every(x=>x.odds!==9&&!x.oddsStale)"));
 assert.equal(run("makeFootballRows(engine,fg,fh,{matches:{}},fn,null).length"),0);
 // The exact numeric market is sourced from full-match Betclic odds and verified team stats.
 context.ts={matches:Object.fromEntries(context.fh.games.map(m=>[m.id,{home_team:{id:m.home.id},away_team:{id:m.away.id},periods:[{period:'All',groups:[{items:[{key:'total_shots',home:17,away:12},{key:'ShotsOnTarget',home:6,away:4},{key:'corners',home:7,away:3}]}]}]}]))};
 context.fo.games.now.markets.push({canonicalMarket:'SHOTS_OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:24.5,odds:1.75}]},{canonicalMarket:'HOME_SHOTS_ON_TARGET_OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:5.5,odds:1.9}]},{canonicalMarket:'CORNERS_OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'UNDER',line:10.5,odds:1.8}]});
 const statsCalc="makeFootballRows(engine,fg,fh,ts,fn,fo)";
 assert.ok(run(statsCalc+".some(x=>x.key==='Tirs'&&x.odds===1.75&&x.score===100)"));
 assert.ok(run(statsCalc+".some(x=>x.key==='Tirs cadrés'&&x.name==='A'&&x.odds===1.9)"));
 assert.ok(run(statsCalc+".every(x=>x.key!=='Corners')"));
 assert.ok(run(calc+".every(x=>!['Tirs','Tirs cadrés','Corners'].includes(x.key))"));
 const cc="makeCornerRows(engine,fg,fh,ts,fn)";
 assert.equal(run(cc+'.length'),26);
 assert.ok(run(cc+".every(x=>x.corner&&x.odds===null&&x.minN===10)"));
 assert.ok(run(cc+".some(x=>x.scope==='total'&&x.line===9.5&&x.plus&&x.l10.hits===10&&x.h2h.n===2&&x.h2h.mean===10)"));
 assert.ok(run(cc+".some(x=>x.scope==='home'&&x.line===6.5&&x.plus&&x.cornerSamples.l10.every(v=>v.mean===7&&v.hits===10)&&x.h2h.mean===5)"));
 assert.ok(run(cc+".some(x=>x.scope==='away'&&x.line===3.5&&!x.plus&&x.cornerSamples.l10.every(v=>v.mean===3&&v.hits===10)&&x.h2h.mean===5)"));
 run("delete ts.matches.A0");
 assert.ok(run(cc+".every(x=>x.minN===9&&x.cornerSamples.l5[0].n===4&&x.cornerSamples.l5[0].requested===5)"));
 run("rankData.corners={state:'ready',rows:"+cc+"};view('football');");
 els.footballCorners.onclick();assert.equal(els.rankTitle.textContent,'Corners – Analyse statistique');assert.equal(els.rankOdds.disabled,true);assert.equal(els.rankOddsControl.hidden,true);assert.equal(els.rankOddsHead.textContent,'Moy. L10 (A / B)');
 els.footballBetclic.onclick();assert.equal(els.rankTitle.textContent,'Classement global · Football');assert.equal(els.rankOdds.disabled,false);assert.equal(els.rankOddsControl.hidden,false);
 console.log('PASS corners : orientations, L5/L10/L20, H2H, données manquantes, absence de cotes, navigation.');
 // Two marginal 8/10 outcomes with disjoint failures must yield 6/10, not 64% or 80%.
 context.jh=JSON.parse(JSON.stringify(context.fh));context.jt=JSON.parse(JSON.stringify(context.ts));
 for(const m of context.jh.games){if(/^[AB][01]$/.test(m.id))m.score='0 - 0';if(/^[AB][23]$/.test(m.id)){const it=context.jt.matches[m.id].periods[0].groups[0].items.find(x=>x.key==='total_shots');it.home=10;it.away=10}}
 context.jo={bookmaker:'Betclic',games:{now:{capturedAt:'2026-12-29T23:00:00Z',kickoff:fixture.kickoff,markets:[{canonicalMarket:'OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:1.5,odds:1.25}]},{canonicalMarket:'SHOTS_OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:24.5,odds:1.35}]},{canonicalMarket:'OVER_UNDER',period:'FULL_TIME',selections:[{canonicalOutcome:'OVER',line:0.5,odds:1.1}]}]}}};
 // restore the previously removed stats row for the disjoint-failure test
 context.jt.matches.A0=JSON.parse(JSON.stringify(context.jt.matches.A1));context.jt.matches.A0.home_team.id='A';
 const jcalc="makeMyMatchRows(engine,fg,jh,jt,fn,makeFootballRows(engine,fg,jh,jt,fn,jo),makeCornerRows(engine,fg,jh,jt,fn))";
 assert.ok(run(jcalc+".some(r=>!r.mixed&&r.minLegOdds===1.25&&r.score===60&&r.l10.hits===6&&r.l10.n===10&&r.l5.hits===1&&r.l5.n===5&&r.odds===null&&r.joint.l10.every(v=>v.hits===6))"));
 assert.ok(run(jcalc+".some(r=>r.mixed&&r.legs.some(l=>l.corner&&l.odds===null))"));
 assert.ok(run(jcalc+".every(r=>r.odds===null&&r.legs.length===2)"));
 assert.ok(run("matchingRankRows("+jcalc+",{min:10,rate:0,odds:1.25}).every(r=>r.minLegOdds>=1.25)"));
 run("delete jt.matches.A0");
 assert.ok(run(jcalc+".some(r=>!r.mixed&&r.minLegOdds===1.25&&r.joint.l10[0].n===9&&r.joint.l10[0].requested===10&&r.joint.l5[0].n===4)"));
 run("rankData.mymatch={state:'ready',rows:"+jcalc+"};");
 els.footballMyMatch.onclick();assert.equal(els.rankTitle.textContent,'MyMatch – Réussites simultanées');assert.equal(els.rankOdds.value,'1.25');assert.equal(els.rankOddsHead.textContent,'Cotes individuelles');assert.equal(els.rankDirectionControl.hidden,true);
 els.footballBetclic.onclick();assert.equal(els.rankDirectionControl.hidden,false);assert.equal(els.rankOdds.value,'1.25');
 console.log('PASS MyMatch : événements simultanés (6/10 et non 8/10), données manquantes, cotes individuelles, seuil 1,25, corners manuels.');
 context.fo.games.now.kickoff='2026-12-30T21:00:00Z';assert.equal(run(calc+'.length'),0);

}
assert.equal(run('perfSeed.length'),6);assert.equal(run('perfSeed.filter(p=>p.odds===null).length'),2);
context.pnow=Date.parse('2026-12-30T23:59:00+01:00');
run("var sample=perfSeed[4];var game={id:sample.matchId,status:'finished',home:{id:sample.homeId},away:{id:sample.awayId},score:'1 - 2'};var sampleStats={matches:{[game.id]:{home_team:{id:game.home.id},away_team:{id:game.away.id},periods:[{period:'All',groups:[{items:[{key:'ShotsOnTarget',home:3,away:5}]}]}]}}};");
assert.equal(run('perfEvaluate(sample,game,sampleStats,engine,pnow).status'),'won');
assert.equal(run('perfEvaluate(sample,game,{matches:{}},engine,pnow).status'),'missing');
assert.equal(run("game.score='1 - 3';perfEvaluate(sample,game,sampleStats,engine,pnow).status"),'lost');
assert.equal(run("game.status='not_started';perfEvaluate(sample,game,sampleStats,engine,pnow).status"),'pending');
assert.equal(run("game.status='postponed';perfEvaluate(sample,game,sampleStats,engine,pnow).status"),'void');
assert.equal(run("game.status='finished';perfEvaluate(sample,{...game,away:{id:'wrong'}},sampleStats,engine,pnow).status"),'missing');
assert.equal(run("perfEvaluate(sample,game,sampleStats,engine,Date.parse('2026-12-30T12:00:00+01:00')).status"),'pending');
assert.equal(run("perfSummary(perfSeed,new Map(perfSeed.map((p,i)=>[p.id,{status:i===2?'lost':'won'}]))).priced"),4);
assert.ok(Math.abs(run("perfSummary(perfSeed,new Map(perfSeed.map((p,i)=>[p.id,{status:i===2?'lost':'won'}]))).roi")+2.5)<1e-8);
assert.equal(run("perfSummary(perfSeed.slice(4),new Map(perfSeed.slice(4).map(p=>[p.id,{status:'won'}]))).roi"),null);
assert.equal(run("perfWindow(perfSeed[0],7,Date.parse('2027-01-06T12:00:00+01:00'))"),false);
assert.equal(run("perfWindow(perfSeed[0],30,Date.parse('2027-01-06T12:00:00+01:00'))"),true);
run("view('football');rankingSelect('performance')");assert.equal(els.perfPanel.hidden,false);assert.equal(els.rankMain.hidden,true);
run("var futureGame={id:'test-new',status:'not_started',kickoff:new Date(Date.now()+3600000).toISOString(),home:{id:'A',name:'A'},away:{id:'B',name:'B'}};perfGames.set(futureGame.id,futureGame);var newRow={id:'test-new|OVER_UNDER|OVER|1.5',matchId:'test-new',name:'Match',marketText:'Plus de 1,5 buts',score:85,odds:1.55,plus:true,footballDirection:'over'}");
assert.equal(run('perfAdd(newRow)'),true);assert.equal(run('perfAdd(newRow)'),false);assert.equal(run("perfLedger.get(newRow.id).odds"),1.55);
assert.equal(run("futureGame.status='finished';perfAdd({...newRow,id:'test-new|OVER_UNDER|OVER|2.5'})"),false);
console.log('PASS suivi : six sélections, date, identité, résultat final, MyMatch AND, données manquantes, ROI sans cotes inventées, période, navigation.');
console.log('PASS classement, filtres, absents, détails, navigation NBA/EL/football, calendrier, reprise et moteur football.');
})().catch(e=>{console.error(e);process.exit(1)});

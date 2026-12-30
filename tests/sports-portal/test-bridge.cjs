const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const local=fs.existsSync(path.join(__dirname,'ranking-bridge.js')),bridge=fs.readFileSync(local?path.join(__dirname,'ranking-bridge.js'):path.join(__dirname,'../../data/sports/ranking-bridge.js'),'utf8');
const formula=fs.readFileSync(path.join(__dirname,'original-ranking.js'),'utf8');const now=Date.now(),future=new Date(now+7200000).toISOString();
const values=[16,16,16,20,20,21,22,23,24,25,16,18,19,20,21,22,23,24,10,9];
const item={id:'g|t|p|PA|15.5|true',name:'Test',g:{date_utc:future,away:{abbreviation:'A'},home:{abbreviation:'B'}},team:{id:'T'},opp:{id:'B'},pid:'p',key:'PA',line:15.5,plus:true,odds:[1.68],rows:values.map((player,i)=>({player,date:new Date(now-(i+1)*86400000).toISOString(),opp:[0,1,18].includes(i)?'B':'C'})),index:{value:81}};
const elrow={player:'EL Test',market:'PLAYER_POINTS',direction:'over',line:15.5,odds:1.6,values:values.slice(0,10),l20_values:values,h2h:[20,9,null,16]};
const events=[],parent={postMessage(v,o){events.push(v)}};
const measure=(rows,key,line,plus)=>{const a=rows.map(r=>r.player),hits=a.filter(v=>plus?v>line:v<line).length;return {n:a.length,hits,rate:100*hits/a.length}};
const ctx=vm.createContext({URLSearchParams,location:{search:'?youpi=ranking',origin:'https://test.example'},parent,window:null,document:{getElementById:()=>({textContent:''})},Date,Intl,setInterval(){},addEventListener(){},uItems:[item],uReady:true,radarBusy:false,radarOdds:{updated_at:future},elCrossBusy:false,elCrossError:'',elCrossData:{date_fr:'test',as_of:future,matches:[{match:['A','B'],time:future,rows:[elrow]}]},playerValue:p=>p,spotStats:{PA:'Points + passes'},availNBA:x=>x,availEL:x=>x,availState:()=>({kind:'pending',label:'Présence non confirmée'}),uMeasure:measure,minuteSummary:()=>'',minuteNBA:()=>[],minuteEL:()=>[],spotFiveLabel:()=>'',spotNBAProjection:()=>'',elCrossKey:{PLAYER_POINTS:'PTS'},elCrossLabels:{PLAYER_POINTS:'Points'},elCrossBinary:()=>false,elContextAvailability:()=>[],elCrossIndex:()=>({value:50}),elCrossMeasure:(r,n)=>measure(r.values.slice(0,n).map(player=>({player})),null,r.line,true),elFetchCross(){}});
ctx.window=ctx;vm.runInContext(formula+'\n'+bridge,ctx);
const d=events[0].data;assert.equal(d.nba.state,'ready');assert.equal(d.nba.rows[0].at.hits,3);assert.equal(d.nba.rows[0].l10.hits,10);assert.equal(d.nba.rows[0].extended.hits,18);assert.equal(Math.round(d.nba.rows[0].score),77);assert.equal(d.el.rows[0].score,d.nba.rows[0].score);assert.equal(d.nba.rows[0].h2h.n,3);assert.equal(d.nba.rows[0].h2h.hits,2);assert.equal(d.nba.rows[0].h2h.mean,14);assert.equal(d.el.rows[0].h2h.hits,2);assert.equal(d.el.rows[0].h2h.n,3);assert.equal(d.el.rows[0].h2h.mean,15);console.log('PASS bridge NBA et EL : score original identique, seuil exact, historique réel.');

(async()=>{
 const archived=Array.from({length:12},(_,i)=>['g'+i,new Date(now-(100+i)*86400000).toISOString(),10+i,5,4,0,0,0]);
 archived.push(['duplicate',item.rows[0].date,100,0,100,0,0,0],['future',future,100,0,100,0,0,0]);
 ctx.fetch=async()=>({ok:true,json:async()=>({schema:1,scope:'regular-season',players:{p:{years:[2026,2025],opponents:{B:archived}}}})});
 events.length=0;vm.runInContext(bridge,ctx);await new Promise(r=>setImmediate(r));
 const result=events.at(-1).data.nba.rows[0];
 assert.equal(result.h2h.source,'archive');assert.equal(result.h2h.n,10);assert.equal(result.h2h.games[0].value,16);assert.equal(result.h2h.games.filter(g=>g.date===item.rows[0].date).length,1);assert.equal(result.h2h.games.some(g=>g.value===200),false);assert.equal(result.l10.hits,10);assert.equal(Math.round(result.score),77);
 console.log('PASS archive : limite 10, dédoublonnage, exclusion du futur, score inchangé.');
})().catch(e=>{console.error(e);process.exit(1)});

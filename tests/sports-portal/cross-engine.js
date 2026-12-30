/* Moteur descriptif indépendant du DOM et des cotes. */
(function(root){
 const metrics=[
 ['goals','Buts',[.5,1.5,2.5],[.5,1.5,2.5,3.5,4.5]],
 ['total_shots','Tirs',[7.5,9.5,11.5,13.5,15.5,17.5],[19.5,21.5,23.5,25.5,27.5,29.5]],
 ['ShotsOnTarget','Tirs cadrés',[1.5,2.5,3.5,4.5,5.5,6.5],[6.5,7.5,8.5,9.5,10.5,11.5]],
 ['corners','Corners',[1.5,2.5,3.5,4.5,5.5,6.5],[6.5,7.5,8.5,9.5,10.5,11.5]]
 ];
 function numeric(v){if(v==null||String(v).trim()==='')return null;const n=Number(v);return Number.isFinite(n)&&n>=0?n:null}
 function pair(m,key,stats){if(key==='goals'){const s=/^(\d+)\s*-\s*(\d+)$/.exec(m.score||'');return s?[+s[1],+s[2]]:[null,null]}const d=stats?.matches?.[m.id];if(!d||d.home_team?.id!==m.home.id||d.away_team?.id!==m.away.id)return [null,null];const item=d.periods?.find(p=>p.period==='All')?.groups?.flatMap(g=>g.items||[]).find(i=>i.key===key);return [numeric(item?.home),numeric(item?.away)]}
 function summarize(values,threshold){const v=values.filter(Number.isFinite),n=v.length,k=v.filter(x=>x>threshold).length;return {n,k,p:n?k/n*100:null,mean:n?v.reduce((s,x)=>s+x,0)/n:null}}
 function analyze(g,scope,opts,select,stats){const sides=['home','away'],samples=sides.map(s=>select(g,s,{...opts,competition:scope}));const out=[];
 for(const [key,label,steps,totals] of metrics){const records=samples.map((ms,i)=>ms.map(m=>{const p=pair(m,key,stats);return m.home.id===g[sides[i]].id?p:[p[1],p[0]]}));
 for(const [i,side] of sides.entries())for(const threshold of steps){const a=summarize(records[i].map(p=>p[0]),threshold),b=summarize(records[1-i].map(p=>p[1]),threshold);out.push(row(g,scope,key,label,side,threshold,a,b))}
 for(const threshold of totals){const values=records.map(rs=>rs.map(p=>p.every(Number.isFinite)?p[0]+p[1]:null));out.push(row(g,scope,key,label,'total',threshold,summarize(values[0],threshold),summarize(values[1],threshold)))}
 }return out}
 function row(g,scope,key,label,side,threshold,a,b){return {matchId:g.id,scope,key,label,side,threshold,a,b,cross:a.mean===null||b.mean===null?null:(a.mean+b.mean)/2,strength:a.p===null||b.p===null?null:Math.min(a.p,b.p),minN:Math.min(a.n,b.n)}}
 const api={metrics,numeric,pair,summarize,analyze};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.CrossEngine=api;
})(typeof globalThis!=='undefined'?globalThis:this);


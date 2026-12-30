const spotWinningThreshold=(line,plus)=>plus?Math.floor(line)+1:Math.ceil(line)-1;
function spotMarginRanking(values,line,plus,binary=false){
 const sample=values.filter(Number.isFinite).slice(0,20);
 const threshold=spotWinningThreshold(line,plus);
 const measure=rows=>{
  const hits=rows.filter(v=>plus?v>line:v<line);
  const atThreshold=binary?0:hits.filter(v=>v===threshold).length;
  return {n:rows.length,hits:hits.length,adjusted:100*(hits.length-atThreshold/2+1)/(rows.length+2)};
 };
 const recent=measure(sample.slice(0,10));
 const extended=measure(sample);
 const score=recent.n<5?null:extended.n>10
  ?Math.min(recent.adjusted,extended.adjusted)
  :recent.adjusted-.2*Math.max(0,recent.adjusted-50);
 return {score,recent,extended};
}


// Keep calculations unrounded until they are displayed, including daily totals.
export const nutrients = ["kcal", "protein", "carbs", "fat"];
// Match Python round for exact half calories (e.g. 464.50 on meal 014).
export function kcalDisplay(kcal) {
  const cents = Math.round(kcal * 100);
  const whole = Math.floor(cents / 100);
  return cents % 100 === 50 ? whole + (whole % 2) : Math.round(cents / 100);
}
export const grams = value => Math.min(1500, Math.max(0, Math.round(Number(value) || 0)));
// Largest-remainder allocation keeps the rounded item masses equal to the
// entered weight. A zero-gram item is excluded from the allocation.
export function scalePortions(items, target) {
  const total=items.reduce((s,it)=>s+it.grams,0);
  if (!(total>0) || !Number.isInteger(target) || target<1) return null;
  const split=items.map((it,i)=>{
    const product=it.grams*target;
    return {i,whole:Math.floor(product/total),fraction:product%total};
  });
  let left=target-split.reduce((n,r)=>n+r.whole,0);
  const result=items.map(it=>({...it}));
  for(const row of split.sort((a,b)=>b.fraction-a.fraction)) {
    const n=row.whole+(left>0?1:0);
    if(left>0) left--;
    if(n>1500) return null;
    result[row.i].grams=n;
  }
  return result;
}
export function totals(items, foods) {
  const out = {grams:0, kcal:0, carbs:0, protein:0, fat:0};
  for (const item of items) {
    const mass = grams(item.grams);
    out.grams += mass;
    for (const key of nutrients) out[key] += mass * foods[item.id][key] / 100;
  }
  return out;
}
export function dateKey(date = new Date()) {
  const two = n => String(n).padStart(2,"0");
  return [date.getFullYear(),two(date.getMonth()+1),two(date.getDate())].join("-");
}
export function lastSeven(iso) {
  return Array.from({length:7},(_,i)=>{
    const date = new Date(iso+"T12:00:00");
    date.setDate(date.getDate() + i - 6);
    return dateKey(date);
  });
}
export function csvData(entries, foods, lang) {
  const labels = ["date","meal","entry","food","grams","kcal","protein_g","carbs_g","fat_g"];
  const rows = [labels];
  entries.forEach((entry,i) => {
    for (const item of entry.items) {
      const sum = totals([item], foods);
      rows.push([entry.date, entry.type, i+1, foods[item.id][lang], item.grams,
                 ...nutrients.map(n=>sum[n].toFixed(3))]);
    }
  });
  // Quote translated names for spreadsheet readers and include UTF-8 BOM.
  return "\ufeff" + rows.map(row => row.map(v=> '"'+String(v).replaceAll('"','""')+'"').join(",")).join("\r\n");
}

import assert from "node:assert/strict";
import {totals, scalePortions, lastSeven, csvData, grams, kcalDisplay} from "../static/math.js";
assert.equal(kcalDisplay(464.50),464);
assert.equal(kcalDisplay(465.50),466);
assert.equal(kcalDisplay(100.51),101);
const foods = {rice:{zh:"米饭",kcal:130,carbs:28.2,protein:2.7,fat:.3}};
const items = [103,142,57,67,26].map(grams=>({id:"rice",grams}));
assert.equal(totals(items,foods).grams,395);
assert.equal(grams(-10),0);
assert.equal(grams(1700),1500);
for(const g of [1,10,377,399,400,750,1500]){
 const updated=scalePortions(items,g);
 assert.equal(totals(updated,foods).grams,g);
 for(let i=0;i<items.length;i++) assert.ok(Math.abs(updated[i].grams-items[i].grams*g/395)<1);
}
assert.equal(scalePortions([{grams:0}],500),null);
assert.equal(scalePortions([{grams:100}],1501),null);
assert.equal(totals(items,foods).grams,395);
assert.equal(lastSeven("2027-01-01")[0],"2026-12-26");
assert.equal(lastSeven("2024-03-01")[5],"2024-02-29");
assert.ok(csvData([{type:"lunch",date:"2026-12-12",items}],foods,"zh").includes("米饭"));
console.log("Portions, nutrients, dates and CSV checks passed.");

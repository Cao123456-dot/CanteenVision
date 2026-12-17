import {copy, dishes, order, icon} from "./content.js";
import {totals, grams, dateKey, lastSeven, csvData, scalePortions, kcalDisplay} from "./math.js";

const $ = id => document.getElementById(id);
const all = sel => document.querySelectorAll(sel);
const languages = ["zh","en"];
const mealTypes = ["breakfast","lunch","dinner","snack"];
const storeKey = "canteen.meals.v1";
const clone = value => JSON.parse(JSON.stringify(value));
const percent = n => (100*n).toFixed(1)+"%";
const source = key => "/samples/"+key+".webp";
const storage = key => { try { return localStorage.getItem(key); } catch { return null; } };
let lang = storage("canteen.language") === "en" ? 1 : 0;
const t = key => copy[key]?.[lang] || key;
const dish = id => dishes[id]?.[lang] || t("own");
const food = id => foods[id][languages[lang]];
const summary = list => totals(list, foods);
let foods = {}, available = [], current = null, items = [], selection = null;
let busy = false, masked = false, saved = false, page = "scan", request, report;
let records = [], day = dateKey(), track, noticeTimer, galleryPage = 0, storageError = false;
const currentItems = () => current?.items || [];
const category = key => ["meat","seafood","poultry","fried"].includes(key) ? "protein" : key;
const candidates = () => (current?.suggestions || []).filter(it=>
  !items.some(entry=>category(entry.id)===category(it.id)));
const sumDay = iso => summary(records.filter(r=>r.date===iso).flatMap(r=>r.items));
const error = key => {
  $("error").hidden = !key;
  $("error").textContent = key ? t(key) : "";
};

async function read(url, opts) {
  const response = await fetch(url, opts);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "retry");
  return data;
}
function toast(key, view=false) {
  clearTimeout(noticeTimer);
  $("toast").innerHTML = icon("check")+t(key)+(view ? `<a href="#log">${t("view")}</a>` : "");
  $("toast").hidden = false;
  noticeTimer = setTimeout(()=>$("toast").hidden=true, 3100);
}
function language() {
  $("toast").hidden = true;
  document.documentElement.lang = lang ? "en" : "zh-CN";
  document.title = "CanteenVision · "+t("scan");
  all("[data-t]").forEach(el=>el.textContent=t(el.dataset.t));
  all("[data-icon]").forEach(el=>el.innerHTML=icon(el.dataset.icon));
  for (const id of ["zoom","prev","next","close","logDate"]) $(id).setAttribute("aria-label",t(id==="logDate"?"date":id));
  $("language").querySelector("span").textContent = lang ? "中文" : "English";
  $("picture").querySelector("button").setAttribute("aria-label", t("close"));
  $("frame").dataset.drop = t("drop");
}
$("language").onclick = () => {
  lang = 1 - lang;
  try { localStorage.setItem("canteen.language",languages[lang]); } catch {}
  language();
  renderScan(); navigate();
};
function navigate() {
  $("toast").hidden = true;
  page = location.hash.slice(1);
  if (!["scan","log","lab"].includes(page)) page = "scan";
  for (const el of all("main>section")) el.hidden = el.id !== page;
  for (const a of all("nav a")) a.setAttribute("aria-current",a.hash==="#"+page?"page":"false");
  if (page==="log") renderLog();
  if (page==="lab") renderLab();
  if (page==="scan") showImage();
  window.scrollTo(0,0);
}
window.addEventListener("hashchange",navigate);

// Dialogs also handle Escape, backdrop clicks and releasing webcam tracks.
function modal(title,html) {
  $("modalTitle").textContent = t(title);
  $("modalBody").innerHTML = html;
  $("modal").showModal();
}
const close = () => $("modal").close();
$("close").onclick = close;
$("modal").onclose = () => {
  track?.getTracks().forEach(track=>track.stop());
  track = null;
  $("modalBody").replaceChildren();
};
for (const dialog of all("dialog")) dialog.addEventListener("click",e=>{
  if (e.target===dialog && !e.target.closest("#modalBody")) {
    const b=dialog.getBoundingClientRect();
    if(e.clientX<b.left || e.clientX>b.right || e.clientY<b.top || e.clientY>b.bottom) dialog.close();
  }
});

function summaryCard(sum,isDay=false,valid=true) {
  const weights = [sum.carbs*4, sum.protein*4, sum.fat*9];
  const keys = ["carbs","protein","fat"];
  return `<div class="summary">
    <div class="line"><h2>${icon("fire")}${t(isDay?"dayTotal":"kcal")}</h2>
      ${isDay || !sum.grams ?
        `<span class="mass">${icon("scale")}${t("mass")} ${sum.grams} g</span>` :
        `<button id="adjust" class="mass" title="${t("calibrate")}" ${busy?"disabled":""}>${t("mass")} ${sum.grams} g ${icon("edit")}</button>`}
    </div>
    <div class="energy"><output id="${isDay?"dailyKcal":"energy"}">${valid?kcalDisplay(sum.kcal):"—"}</output> kcal</div>
    <div class="bar" aria-hidden="true">${keys.map((k,i)=>`<i class="${k}" style="flex:${weights[i]}"></i>`).join("")}</div>
    <div class="macros">${keys.map(k=>`<div><span><i class="dot ${k}"></i>${t(k)}</span><b>${valid?sum[k].toFixed(1):"—"} <small>g</small></b></div>`).join("")}</div>
  </div>`;
}
function refresh() {
  const sum=summary(items);
  $("summary").innerHTML=summaryCard(sum,false,!!items.length);
  if ($("adjust")) $("adjust").onclick=calibrate;
  const extra=candidates();
  $("suggest").hidden=busy || !extra.length;
  $("suggest").innerHTML=`<span>${t("propose")} · ${extra.map(c=>food(c.id)).join(" / ")}</span><b>${t("verify")} ›</b>`;
  $("save").disabled = busy || sum.grams===0 || saved;
  $("save").querySelector("span").textContent = t(saved?"already":"save");
  $("reset").hidden = !current || JSON.stringify(items)===JSON.stringify(current.items);
  $("add").disabled = busy || !foods.rice;
  $("status").hidden = busy || !!items.length;
  $("status").textContent = t(current && !current.items.length?"empty":"manual");
}
function calibrate() {
  modal("calibrate",`<p>${t("scaleInfo")}</p>
    <label class="field">${t("mass")} (g)<input id="target" type="number" inputmode="numeric" min="1" max="${items.length*1500}" step="1" required value="${summary(items).grams}"></label>
    <p id="scaled"></p>${controls("apply")}`);
  const target=$("target");
  target.oninput=()=>{
    const updated=scalePortions(items,Number(target.value));
    $("confirm").disabled=!updated;
    $("scaled").textContent=updated ? t("estimated")+" · "+kcalDisplay(summary(updated).kcal)+" kcal" : t("scaleError");
  };
  target.oninput(); target.select();
  target.onkeydown=e=>{if(e.key==="Enter") $("confirm").click();};
  $("cancel").onclick=close;
  $("confirm").onclick=()=>{
    const updated=scalePortions(items,Number(target.value));
    if (!updated) return;
    items=updated; saved=false; close(); renderItems();
  };
}
$("suggest").onclick=()=>{
  const found=candidates();
  modal("candidates",`<p>${t("explain")}</p>`+found.map((it,i)=>`<div class="proposal">
    <img alt="${food(it.id)}" src="data:image/jpeg;base64,${it.preview}">
    <div><strong>${food(it.id)}</strong><p>${it.grams} g · ${kcalDisplay(summary([it]).kcal)} kcal</p>
    <small>${t("conf")} ${percent(it.score)}</small></div>
    <button class="btn" data-accept="${i}">${t("plus")}</button></div>`).join(""));
  all("[data-accept]").forEach(b=>b.onclick=()=>{
    const {id,grams}=found[Number(b.dataset.accept)];
    items.push({id,grams}); saved=false; close(); renderItems();
  });
};
function renderItems() {
  const list=$("items");
  list.replaceChildren();
  const options=Object.keys(foods).map(k=>`<option value="${k}">${food(k)}</option>`).join("");
  items.forEach((item,index)=>{
    const row=document.createElement("li");
    row.className="row";
    row.innerHTML=`<label class="food">
       <span class="dot" style="background:${foods[item.id].color}"></span>
       <span class="foodName">${food(item.id)}</span>${icon("down")}
       <select aria-label="${t("food")} ${index+1}">${options}</select>
      </label>
      <label class="grams"><input aria-label="${food(item.id)} (g)" type="number" min="0" max="1500" step="1" inputmode="numeric" value="${item.grams}">g</label>
      <span class="rowKcal"><b>${kcalDisplay(summary([item]).kcal)}</b> kcal</span>
      <button class="icon" aria-label="${t("remove")} ${food(item.id)}">${icon("close")}</button>`;
    const select=row.querySelector("select"), input=row.querySelector("input");
    select.value=item.id;
    select.onchange=()=>{
      item.id=select.value;
      saved=false; renderItems();
      $("items").children[index].querySelector("select").focus();
    };
    input.onfocus=()=>input.select();
    input.oninput=()=>{
      item.grams=grams(input.value);
      if (input.value!=="" && Number(input.value)!==item.grams) input.value=item.grams;
      row.querySelector("b").textContent=kcalDisplay(summary([item]).kcal);
      saved=false; refresh();
    };
    input.onchange=()=>input.value=item.grams;
    row.querySelector("button").onclick=()=>{ items.splice(index,1); saved=false; renderItems(); };
    list.append(row);
  });
  refresh();
}
$("reset").onclick=()=>{items=clone(currentItems()); saved=false; renderItems();};
$("add").onclick=()=>{
  modal("add",`<div class="foodList">${Object.entries(foods).map(([id,f])=>
    `<button data-add="${id}"><b>${food(id)}</b><span>${f.kcal} kcal / 100 g</span></button>`).join("")}</div>`);
  all("[data-add]").forEach(b=>b.onclick=()=>{
    const id=b.dataset.add;
    items.push({id,grams:foods[id].portion}); saved=false;
    close(); renderItems();
    $("items").lastElementChild.querySelector("input").focus();
  });
};
$("details").onclick=()=>{
  const html=currentItems().map(it=>`<tr><td>${food(it.id)}<small>${it.labels.join(", ")}</small></td>
      <td>${percent(it.score)}</td><td>${percent(it.area)}</td><td>${foods[it.id].kcal}</td></tr>`).join("");
  modal("original",`<p>YOLOv8n-seg · ${t("ms")} ${current.ms} ms</p>
    <table class="detail"><thead><tr><th>${t("model")}</th><th>${t("conf")}</th><th>${t("area")}</th><th>kcal / 100 g</th></tr></thead><tbody>${html}</tbody></table>
    <p>${t("supplement")} · ${current.review_ms} ms<br>${current.suggestions.length?
       t("proposal")+" · "+current.suggestions.map(it=>food(it.id)).join(" / "):t("noneFound")}</p>
    <p>${t("how")}</p><p>${t("how2")}</p>`);
};

function showImage() {
  const picture=$("photo");
  $("blank").hidden=!!current || busy;
  $("loading").hidden=!busy;
  picture.hidden=!current;
  $("caption").hidden=$("zoom").hidden=!current || busy;
  $("modes").hidden=$("details").hidden=busy || !currentItems().length;
  $("markers").replaceChildren();
  if (!current) { picture.removeAttribute("src"); return; }
  $("caption").textContent=selection ? t("example")+"  ·  "+dish(selection) : t("own");
  $("raw").setAttribute("aria-pressed",String(!masked));
  $("mask").setAttribute("aria-pressed",String(masked));
  // Use the full image for mask inspection and for every personal upload.
  picture.classList.toggle("cover",!!selection && !masked);
  picture.alt=dish(selection);
  const url="data:image/jpeg;base64,"+(masked?current.overlay:current.original);
  if (picture.getAttribute("src")!==url) picture.src=url;
  if (masked) drawMarkers();
}
function drawMarkers() {
  const box=$("markers"); box.replaceChildren();
  if (!masked || !current || busy || !box.clientWidth) return;
  const w=box.clientWidth,h=box.clientHeight;
  const ratio=Math.min(w/current.width,h/current.height);
  for(const item of current.items) {
    const [x,y]=item.anchor;
    const dot=document.createElement("i"); dot.className="marker";
    dot.style.left=(w/2+(x-.5)*ratio*current.width)+"px";
    dot.style.top=(h/2+(y-.5)*ratio*current.height)+"px";
    dot.style.background=foods[item.id].color;
    dot.title=food(item.id)+" · "+percent(item.score);
    box.append(dot);
  }
}
new ResizeObserver(drawMarkers).observe($("frame"));
$("zoom").onclick=()=>{$("picture").querySelector("img").src=$("photo").src; $("picture").showModal();};
$("picture").onclick=()=>$("picture").close();
$("raw").onclick=()=>{masked=false; showImage();};
$("mask").onclick=()=>{masked=true; showImage();};

function gallery() {
  const list=$("examples");
  list.closest(".gallery").hidden=!available.length;
  list.replaceChildren();
  for(const key of available.slice(galleryPage*4,galleryPage*4+4)){
    const b=document.createElement("button"); b.dataset.sample=key;
    b.innerHTML=`<img loading="lazy" alt="" src="${source(key)}"><span>${dish(key)}</span>`;
    b.setAttribute("aria-pressed",String(key===selection));
    b.onclick=()=>analyze({sample:key});
    list.append(b);
  }
  $("prev").disabled=galleryPage===0;
  $("next").disabled=galleryPage*4+4>=available.length;
}
$("prev").onclick=()=>{galleryPage--; gallery();};
$("next").onclick=()=>{galleryPage++; gallery();};
function renderScan() { gallery(); showImage(); renderItems(); }

async function analyze({sample=null,file=null}) {
  if (file && file.size>20*1024*1024) return error("tooLarge");
  request?.abort();
  const controller=new AbortController(); request=controller;
  busy=true; error(""); showImage(); refresh();
  $("items").inert=true; $("reset").disabled=true;
  const body=new FormData();
  if (file) body.append("photo",file,"meal.jpg"); else body.append("sample",sample);
  try {
    const data=await read("/api/analyze",{method:"POST",body,signal:controller.signal});
    if (controller!==request) return;
    current=data; selection=sample; items=clone(data.items); saved=false; masked=false;
    if(sample) galleryPage=Math.max(0,Math.floor(available.indexOf(sample)/4));
  } catch(e) {
    if (controller===request) error(Object.hasOwn(copy,e.message)?e.message:"retry");
  } finally {
    if (controller===request) {
      busy=false; $("items").inert=false; $("reset").disabled=false; renderScan();
    }
  }
}
$("upload").onclick=$("blank").onclick=()=>$("file").click();
for (const input of [$("file"),$("camera")]) input.onchange=()=>{
  const file=input.files[0]; if(file) analyze({file});
  input.value="";
};
window.addEventListener("dragover",e=>{
  e.preventDefault(); if(page==="scan") $("frame").classList.add("drag");
});
window.addEventListener("dragleave",e=>{if(!e.relatedTarget) $("frame").classList.remove("drag");});
window.addEventListener("drop",e=>{
  e.preventDefault(); $("frame").classList.remove("drag");
  if (page==="scan" && e.dataTransfer.files[0] && !$("modal").open) analyze({file:e.dataTransfer.files[0]});
});
$("cameraButton").onclick=async()=>{
  if (matchMedia("(pointer:coarse)").matches || !navigator.mediaDevices?.getUserMedia) return $("camera").click();
  modal("snap",`<p id="connecting">${t("cameraStart")}</p><video id="preview" autoplay muted playsinline></video><button id="capture" class="btn wide" disabled>${t("take")}</button>`);
  const video=$("preview");
  try {
    const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:"environment"},audio:false});
    if (!$("modal").open || $("preview")!==video) {stream.getTracks().forEach(s=>s.stop());return;}
    track=stream; video.srcObject=stream;
    video.onloadeddata=()=>{if($("capture")) {$("capture").disabled=false; $("connecting").hidden=true;}};
    $("capture").onclick=()=>{
      const canvas=document.createElement("canvas");
      canvas.width=video.videoWidth; canvas.height=video.videoHeight;
      canvas.getContext("2d").drawImage(video,0,0); close();
      canvas.toBlob(file=>file?analyze({file}):error("cameraError"),"image/jpeg",.95);
    };
  } catch { if ($("preview")===video) {close(); error("cameraError");} }
};

// The journal is local to the current browser origin. Never persist pixels.
function loadRecords() {
  const raw=storage(storeKey);
  if (!raw) return [];
  const rows=JSON.parse(raw);
  if (!Array.isArray(rows) || rows.some(row=>
    !/^\d{4}-\d\d-\d\d$/.test(row.date) || !mealTypes.includes(row.type) ||
    !Array.isArray(row.items) || !row.items.every(it=>Object.hasOwn(foods,it.id) && grams(it.grams)===it.grams)
  )) throw Error("invalid records");
  return rows;
}
function persist(next) {
  try {
    if(storageError) throw Error("invalid records");
    localStorage.setItem(storeKey,JSON.stringify(next));
    records=next; return true;
  } catch { error("localFail"); return false; }
}
function controls(action,red=false) {
  return `<div class="controls"><button class="btn flat" id="cancel">${t("cancel")}</button>
    <button id="confirm" class="btn ${red?"red":""}">${t(action)}</button></div>`;
}
$("save").onclick=()=>{
  const hour=new Date().getHours();
  const defaultMeal=hour<5?3:hour<10?0:hour<15?1:hour<21?2:3;
  modal("save",`<div class="saveTotal">${kcalDisplay(summary(items).kcal)} kcal <small>${summary(items).grams} g</small></div>
    <label class="field">${t("date")}<input type="date" id="mealDate" value="${dateKey()}" min="1900-01-01" max="9999-12-31" required></label>
    <label class="field">${t("meal")}<select id="mealType">${mealTypes.map((m,i)=>`<option ${defaultMeal===i?"selected":""} value="${m}">${t(m)}</option>`).join("")}</select></label>
    <p>${t("logIntro")}</p>${controls("confirm")}`);
  $("cancel").onclick=close;
  $("confirm").onclick=()=>{
    if (!$("mealDate").reportValidity()) return;
    const record={date:$("mealDate").value,type:$("mealType").value,
      items:items.filter(i=>i.grams>0).map(({id,grams})=>({id,grams}))};
    if (!record.items.length) return;
    close();
    if (!persist([record,...records])) return;
    day=record.date; saved=true; refresh(); toast("saved",true);
  };
};
function renderLog() {
  $("logDate").value=day;
  $("export").disabled=!records.length;
  $("daySummary").innerHTML=summaryCard(sumDay(day),true);
  const days=lastSeven(day).map(iso=>({iso,value:kcalDisplay(sumDay(iso).kcal)}));
  const max=Math.max(1,...days.map(d=>d.value));
  $("week").innerHTML=days.map(d=>`<button data-day="${d.iso}" aria-pressed="${d.iso===day}">
    <b>${d.value}</b><span style="height:${Math.max(3,100*d.value/max)}px"></span><small>${d.iso.slice(5).replace("-","/")}</small></button>`).join("");
  all("[data-day]").forEach(b=>b.onclick=()=>{day=b.dataset.day;renderLog();});
  const meals=$("meals"); meals.replaceChildren();
  const matching=records.map((r,i)=>({r,i})).filter(({r})=>r.date===day)
    .sort((a,b)=>mealTypes.indexOf(a.r.type)-mealTypes.indexOf(b.r.type));
  if(!matching.length) meals.innerHTML=`<p class="none">${icon("calendar")}${t("none")}</p>`;
  for(const {r,i} of matching) {
    const box=document.createElement("div");
    box.className="entry";
    box.innerHTML=`<div class="line"><h3>${t(r.type)}</h3>
      <strong>${kcalDisplay(summary(r.items).kcal)} kcal</strong>
      <button class="icon" aria-label="${t("delete")} ${t(r.type)}">${icon("trash")}</button></div>
      <p>${r.items.map(it=>food(it.id)+" "+it.grams+" g").join(" · ")}</p>`;
    box.querySelector("button").onclick=()=>{
      modal("deleteQ",`<p>${r.date} · ${t(r.type)} · ${kcalDisplay(summary(r.items).kcal)} kcal</p><p>${t("undo")}</p>${controls("delete",true)}`);
      $("cancel").onclick=close;
      $("confirm").onclick=()=>{close(); if(persist(records.filter((_,index)=>i!==index))) {
        saved=false; refresh(); renderLog(); toast("deleted");
      }};
    };
    meals.append(box);
  }
}
$("logDate").onchange=()=>{ if ($("logDate").value && $("logDate").reportValidity()) day=$("logDate").value; renderLog(); };
$("today").onclick=()=>{day=dateKey();renderLog();};
$("export").onclick=()=>{
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([csvData(records,foods,languages[lang])],{type:"text/csv;charset=utf-8;"}));
  link.download="CanteenVision-"+dateKey()+".csv"; link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),2000);
};
addEventListener("storage",e=>{
  if(e.key!==storeKey && e.key!==null) return;
  try{records=loadRecords(); storageError=false; saved=false; refresh(); if(page==="log")renderLog();}
  catch{storageError=true;error("localFail");}
});

function energyTable(bench) {
  if (!bench) return "";
  const summary = [["trainCount",bench.train],["testCount",bench.test],["maskCount",bench.covered]]
    .map(([key,n])=>t(key)+" "+n).join(" · ");
  const methods = [["train_median","energyBase"],["app","energyApp"],
                   ["area","energyArea"],["group_areas","energyGroups"]];
  const ceiling = Math.max(1,...methods.map(([key])=>bench.all_kcal[key].mae));
  const rows = methods.map(([key,name])=>{
    const m = bench.all_kcal[key];
    return `<tr><td>${t(name)}</td><td><span class="errorBar" aria-hidden="true"><i style="width:${percent(m.mae/ceiling)}"></i></span>${m.mae.toFixed(2)}</td><td>${m.median_ae.toFixed(2)}</td></tr>`;
  }).join("");
  return `<section class="panel body energyBench" id="energyBench"><h2>${t("calorieBench")}</h2>
    <p>${summary}</p><div class="tableWrap"><table><thead><tr>
    <th>${t("energyRule")}</th><th>${t("meanAbs")}</th><th>${t("medAbs")}</th></tr></thead>
    <tbody>${rows}</tbody></table></div><p>${t("energyExplain")}</p></section>`;
}

function renderLab() {
  const root=$("results");
  if (!report) {root.textContent=t("unavailable"); return;}
  const group = id => id==="protein"?t("groupProtein"):food(id);
  const labels = (xs,others,css) => xs.map(id=>`<span class="${others.includes(id)?"":css}">${group(id)}</span>`).join(" · ");
  const values = ["top1","all_masks","filtered","review"].map(key=>[key,report.metrics[key]]).map(([key,m])=>
    `<tr class="${key}"><td>${t(key==="review"?"both":key)}</td><td>${percent(m.precision)}</td><td>${percent(m.recall)}</td>
    <td>${percent(m.f1)}</td><td>${m.exact}/${report.images}</td></tr>`).join("");
  root.innerHTML=`<div class="labGrid"><div class="panel body">
    <h2>${t("experiment")}</h2><div class="tableWrap"><table><thead><tr>
    ${["method","precision","recall"].map(k=>`<th>${t(k)}</th>`).join("")}<th>F1</th><th>${t("exact")}</th>
    </tr></thead><tbody>${values}</tbody></table></div><p>${t("extraInfo")}</p><p>${t("note1")}</p></div>
    <div class="panel body protocol"><h2>${t("protocol")}</h2><p>${t("labText")}</p>
    <b>${t("passes")}<br>${report.median_ms} / ${report.two_pass_ms} ms</b><p>${t("warning")}</p></div></div>
    ${energyTable(report.overhead)}
    <div class="panel body comparison"><h2>${t("review")}</h2><p>${t("note2")}</p>
    ${report.results.map(r=>`<button data-run="${r.photo}" ${available.includes(r.photo)?"":"disabled"}>
     <img alt="" src="${available.includes(r.photo)?source(r.photo):"/static/logo.svg"}">
     <b>${r.photo} · ${dish(r.photo)}</b>
     <div><small>${t("labels")}</small>${labels(r.reference,r.filtered,"miss")}</div>
     <div><small>${t("hits")}</small>${labels(r.filtered,r.reference,"extra")}
     ${r.suggested.length?`<small>${t("proposal")} · ${r.suggested.map(k=>`<span class="${r.reference.includes(k)?"recovered":"extra"}">${group(k)}</span>`).join(" / ")}</small>`:""}</div>
     <strong>${r.kcal_estimate} kcal</strong>${icon("right")}</button>`).join("")}
    </div>`;
  all("[data-run]").forEach(b=>b.onclick=()=>{location.hash="scan";analyze({sample:b.dataset.run});});
}

async function start() {
  language();
  try {
    const [table,samples,experiment]=await Promise.all([read("/api/foods"),read("/api/samples"),read("/api/experiment").catch(()=>null)]);
    foods=table; available=order.filter(id=>samples.includes(id)); report=experiment;
    try {records=loadRecords();} catch{storageError=true;}
    renderScan(); navigate();
    if(available.length) await analyze({sample:available[0]});
    if(storageError) error("localFail");
  } catch(e) {console.error(e); error("retry");}
}
start();

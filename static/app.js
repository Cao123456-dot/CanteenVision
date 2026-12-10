const $ = (id) => document.getElementById(id);
let foods;
let items = [];
let activeRequest;
let original = "";
let overlay = "";
let objectURL;
let showingOverlay = false;

const foodRequest = fetch("/api/foods").then((response) => {
  if (!response.ok) throw new Error("无法加载营养参考表。");
  return response.json();
});
foodRequest.then((data) => { foods = data; }).catch((error) => setStatus(error.message, "error"));

function setStatus(message, tone = "") {
  $("status").textContent = message;
  $("status").hidden = !message;
  $("status").dataset.tone = tone;
}

function grams(value) {
  return Math.max(0, Math.min(1500, Number(value) || 0));
}

function totals() {
  const sum = {kcal: 0, protein: 0, fat: 0, carbs: 0};
  for (const item of items) {
    for (const key in sum) sum[key] += grams(item.grams) * foods[item.id][key] / 100;
  }
  $("energy").textContent = items.length ? Math.round(sum.kcal) : "—";
  for (const key of ["protein", "fat", "carbs"]) {
    $(key).textContent = items.length ? `${sum[key].toFixed(1)} g` : "—";
  }
  $("note").hidden = !items.length;
}

function renderItems() {
  $("items").replaceChildren();
  for (const item of items) {
    const row = document.createElement("li");
    const food = document.createElement("div");
    food.className = "food";
    const select = document.createElement("select");
    select.setAttribute("aria-label", "食物种类");
    for (const [key, entry] of Object.entries(foods)) select.add(new Option(entry.zh, key));
    select.value = item.id;
    food.append(select);
    const hint = document.createElement("small");
    hint.textContent = item.labels?.length ? `模型标签 ${item.labels.join(", ")}` : "手动调整";
    food.append(hint);
    select.onchange = () => {
      item.id = select.value;
      item.labels = [];
      hint.textContent = "手动调整";
      totals();
    };
    const weight = document.createElement("label");
    weight.className = "grams";
    const input = document.createElement("input");
    input.type = "number";
    input.inputMode = "numeric";
    input.min = "0";
    input.max = "1500";
    input.value = item.grams;
    input.setAttribute("aria-label", "估算重量（克）");
    input.oninput = () => {
      item.grams = grams(input.value);
      totals();
    };
    input.onchange = () => { input.value = item.grams; };
    weight.append(input, "g");
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove";
    remove.textContent = "×";
    remove.setAttribute("aria-label", "移除此食物");
    remove.onclick = () => {
      items = items.filter((entry) => entry !== item);
      renderItems();
      if (!items.length) setStatus("可以添加食物，或上传另一张照片。");
    };
    row.append(food, weight, remove);
    $("items").append(row);
  }
  totals();
}

function showPhoto() {
  const source = showingOverlay ? overlay : original;
  $("photo").hidden = !source;
  $("empty").hidden = !!source;
  if (source) $("photo").src = source;
  $("toggle").hidden = !overlay || !original;
  $("toggle").textContent = showingOverlay ? "看原图" : "看识别区域";
}

$("photo").addEventListener("error", () => {
  if (overlay && !showingOverlay) {
    showingOverlay = true;
    original = "";
    showPhoto();
  } else {
    $("photo").hidden = true;
    $("empty").hidden = false;
  }
});
$("toggle").onclick = () => { showingOverlay = !showingOverlay; showPhoto(); };
$("add").onclick = async () => {
  try {
    foods = await foodRequest;
    items.push({id: "rice", grams: foods.rice.portion});
    setStatus("");
    renderItems();
    $("items").lastElementChild.querySelector("select").focus();
  } catch (error) {
    setStatus(error.message, "error");
  }
};

async function requestAnalysis({file, sample}) {
  activeRequest?.abort();
  const controller = new AbortController();
  activeRequest = controller;
  if (objectURL) URL.revokeObjectURL(objectURL);
  objectURL = file ? URL.createObjectURL(file) : null;
  original = objectURL || `/samples/${sample}.webp`;
  overlay = "";
  showingOverlay = false;
  for (const button of document.querySelectorAll(".sample")) {
    button.setAttribute("aria-pressed", button.dataset.sample === sample ? "true" : "false");
  }
  showPhoto();
  items = [];
  renderItems();
  $("add").disabled = true;
  setStatus("正在识别餐食…");
  const data = new FormData();
  if (file) data.append("photo", file);
  else data.append("sample", sample);
  try {
    foods = await foodRequest;
    const response = await fetch("/api/analyze", {method: "POST", body: data, signal: controller.signal});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "识别失败，请重试。");
    if (activeRequest !== controller) return;
    overlay = `data:image/jpeg;base64,${result.overlay}`;
    showingOverlay = !!result.items.length;
    items = result.items;
    showPhoto();
    setStatus(items.length ? "" : "这张照片没有识别到可估算的食物。可手动添加，或换一张照片。");
    renderItems();
  } catch (error) {
    if (error.name !== "AbortError" && activeRequest === controller) {
      setStatus(error instanceof TypeError ? "无法连接识别服务，请重试。" : error.message, "error");
    }
  } finally {
    if (activeRequest === controller) $("add").disabled = false;
  }
}

for (const input of [$("file"), $("camera")]) {
  input.addEventListener("change", () => {
    const file = input.files[0];
    if (file) requestAnalysis({file});
    input.value = "";
  });
}
for (const sample of document.querySelectorAll(".sample")) {
  sample.onclick = () => requestAnalysis({sample: sample.dataset.sample});
}
fetch("/api/samples").then((response) => response.json()).then((available) => {
  for (const button of document.querySelectorAll(".sample")) {
    if (!available.includes(button.dataset.sample)) continue;
    button.querySelector("img").src = `/samples/${button.dataset.sample}.webp`;
    button.hidden = false;
  }
  $("examples").hidden = !available.length;
}).catch(() => { $("examples").hidden = true; });

// Optional end-to-end check. Start the app, then run node tests/browser.cjs.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const path=require("node:path");
const fs=require("node:fs");
const url=process.argv[2]||"http://127.0.0.1:8501/";
const out=process.env.CV_CAPTURE;
(async()=>{
 const browser=await chromium.launch({channel:"msedge",headless:true,args:["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"]});
 try {
  const page=await browser.newPage({viewport:{width:1280,height:800},acceptDownloads:true});
  const errors=[];
  page.on("pageerror",e=>errors.push(String(e)));
  page.setDefaultTimeout(5000);
  const click=sel=>page.locator(sel).first().click();
  const snap=async key=>{ if(out) await page.screenshot({path:path.join(out,key+".png"),fullPage:true}); };
  const energy=n=>page.waitForFunction(v=>document.querySelector("#energy")?.textContent===String(v),n);
  const meal=async id=>{
    await click('[data-sample="'+id+'"]');
    await page.waitForSelector("#loading",{state:"hidden"});
  };
  await page.goto(url);
  await energy(524);
  assert.equal(await page.locator("#items li").count(),5);
  await snap("scan");
  await click("#mask");
  assert.equal(await page.locator(".marker").count(),5);
  await click("#details");
  assert.match(await page.locator("#modalBody").innerText(),/67.1%/);
  await click("#close"); await click("#raw");
  await page.locator("#items input").nth(1).fill("100");
  await energy(470);
  await click("#save"); await page.selectOption("#mealType","lunch"); await click("#confirm");
  assert.ok(await page.isDisabled("#save"));
  await click('nav a[href="#log"]');
  await page.waitForSelector("#dailyKcal");
  assert.equal(await page.textContent("#dailyKcal"),"470");
  await page.reload(); await page.waitForSelector(".entry");
  const download=page.waitForEvent("download"); await click("#export");
  const csv=fs.readFileSync(await (await download).path(),"utf8");
  assert.match(csv,/"米饭","100","130.000"/); assert.equal(csv.split("\n").length,6);
  await click('nav a[href="#scan"]'); await energy(524);
  await click("#adjust"); await page.fill("#target","400"); await click("#confirm");
  const g=await page.locator("#items input").evaluateAll(els=>els.reduce((s,el)=>s+Number(el.value),0));
  assert.equal(g,400); await click("#reset"); await energy(524);
  await click("#add"); await click('[data-add="oil"]'); await energy(569);
  await page.locator("#items .icon").last().click(); await energy(524);
  await page.locator("#items select").first().selectOption("egg"); await energy(670);
  await meal("016"); await energy(564);
  await meal("014"); await energy(464);
  await click("#suggest"); await snap("review"); await click("[data-accept]"); await energy(562);
  assert.ok(!await page.isVisible("#suggest"));
  await click("#save"); await page.selectOption("#mealType","dinner"); await click("#confirm");
  await click('nav a[href="#log"]');
  await page.waitForFunction(()=>document.querySelector("#dailyKcal").textContent==="1032");
  await page.waitForTimeout(150); await snap("log");
  await click(".entry .icon"); await click("#cancel");
  assert.equal(await page.locator(".entry").count(),2);
  await click(".entry .icon"); await click("#confirm");
  assert.equal(await page.textContent("#dailyKcal"),"562");
  await click('nav a[href="#lab"]'); await page.waitForSelector(".comparison");
  assert.equal(await page.locator("[data-run]").count(),9);
  assert.equal(await page.locator("#energyBench tbody tr").count(),4);
  assert.match(await page.innerText("#energyBench"),/119\.48/);
  await click("#language"); await snap("lab");
  assert.match(await page.innerText("#energyBench"),/Energy error/);
  await click('[data-run="015"]'); await energy(199);
  await click("#next"); await click("#prev"); await click("#prev");
  await page.setInputFiles("#file",path.resolve("data/images/016.webp"));await energy(564);
  assert.equal(await page.innerText("#caption"),"My photo");
  await page.setInputFiles("#file",{name:"bad.png",mimeType:"image/png",buffer:Buffer.from("bad")});
  await page.waitForSelector("#error"); await energy(564);
  await click("#cameraButton"); await page.waitForSelector("#capture:enabled"); await click("#capture");
  await page.waitForSelector("#loading",{state:"hidden"});
  await meal("011"); await energy(524);
  for (const width of [320,390,768,1024,1440]){
    await page.setViewportSize({width,height:820});
    for(const link of ["log","lab","scan"]){
      await click('nav a[href="#'+link+'"]'); await page.waitForSelector("#"+link);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),link+width);
      if(width===390) await snap("mobile-"+link);
    }
  }
  await click("#language"); await page.setViewportSize({width:390,height:844}); await snap("mobile-zh");
  assert.deepEqual(errors,[]);
  console.log("Browser passed: upload, camera, 9 meals, overlay, corrections, mass, rotation review, persistence, daily sum, delete, CSV, language and layout.");
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});

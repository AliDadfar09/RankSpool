'use strict';
// Run from the checkout root with Node 20+ and playwright-core. No local server.
const {chromium}=require('playwright-core');
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const env=process.env;
const folder=path.resolve(env.CAPTURE_DIR||'frames');
const width=Number(env.CSS_WIDTH||1440);
const height=width*9/16;
assert(Number.isInteger(height)&&width>=1280);
const dpr=1920/width;
const source=path.resolve(env.STUDIO_HTML||'rankspool/ui/index.html');
const chrome=env.CHROME_PATH||['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find(fs.existsSync);
assert(chrome&&fs.existsSync(chrome),'Set CHROME_PATH to a Chrome executable');
assert(fs.existsSync(source),'Run from the RankSpool checkout root');
fs.mkdirSync(folder,{recursive:true});
const sequence=[];
const nav=k=>'button[data-act="nav"][data-value="'+k+'"]';
const act=k=>'button[data-act="'+k+'"]';
(async()=>{
  const browser=await chromium.launch({executablePath:chrome,headless:true,args:['--disable-background-networking','--hide-scrollbars','--force-color-profile=srgb']});
  try {
    const context=await browser.newContext({viewport:{width,height}, deviceScaleFactor:dpr, locale:'en-US',timezoneId:'Asia/Dubai',reducedMotion:'reduce', colorScheme:'dark', serviceWorkers:'block'});
    await context.route(/^https?:\/\//, route=>route.abort());
    const page=await context.newPage();
    const failures=[];
    page.setDefaultTimeout(6000);
    page.on('pageerror', e=>failures.push(e.message));
    await page.goto(pathToFileURL(source).href,{waitUntil:'load'});
    const motionFrame=async()=>page.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))});
    const pos=async locator=>{
      const b=await locator.boundingBox();
      assert(b,'Expected an element rectangle');
      const rect={x:Math.round(b.x*dpr),y:Math.round(b.y*dpr),w:Math.round(b.width*dpr),h:Math.round(b.height*dpr)};
      return {...rect,cx:Math.round((b.x+b.width/2)*dpr),cy:Math.round((b.y+b.height/2)*dpr)};
    };
    const shot=async(title,target,detail,motion,seconds,action='click')=>{
      if(sequence.at(-1)?.action!=='hover')await page.mouse.move(1,1);
      const aim=typeof target==='string'?page.locator(target):target;
      await aim.waitFor({state:'visible'});
      await motionFrame();
      let p=await pos(aim);
      if(p.y<0 || p.y+p.h>1080){
        await aim.evaluate(el=>el.scrollIntoView({block:'center',inline:'center',behavior:'instant'}));
        await motionFrame();
        p=await pos(aim);
      }
      assert(p.cx>0&&p.cy>0&&p.cx<1920&&p.cy<1080,JSON.stringify(p));
      const anchor=typeof detail==='string'?page.locator(detail).first():detail;
      const box=await pos(anchor);
      const focus={x:box.cx, y:box.cy, w:box.w,h:box.h};
      const file=String(sequence.length+1).padStart(2,'0')+'.png';
      const image=await page.screenshot({path:path.join(folder,file),scale:'device',animations:'disabled',caret:'hide',fullPage:false});
      assert.equal(image.readUInt32BE(16),1920);
      assert.equal(image.readUInt32BE(20),1080);
      const entry={file,title,action,x:p.cx,y:p.cy,focus,motion,seconds};
      sequence.push(entry);
      console.log(JSON.stringify(entry));
      if(action==='click')await aim.click();
      if(action==='hover')await aim.hover();
    };
    await page.locator('#spool').waitFor();
    await shot('GitHub Radar','[data-act="topic"][data-value="peft"]','.hero','Ease back from the spool, then pan down to PEFT',2.4);
    assert.equal((await page.locator('#grid .card').count()),5);
    await shot('Filter by PEFT',act('find-filtered'),'#topics','Travel along the topic row to Check first 5',1.6);
    await shot('Inspect five projects',act('finder-examples'),'#finder-input','Tilt up toward Examples, switching to the recorded pair',1.7);
    await page.locator('.match a').waitFor();
    assert.match(await page.locator('#finder-output').innerText(),/checkpoint-6000/);
    await shot('One matching layout','.match a','.finder-counts','Zoom into 1,128 files and glide toward the PEFT link',2.0,'hover');
    await shot('A pinned checkpoint',nav('lab'),'.match','Hold on the filenames, then sweep left to Playground',1.8);
    await shot('Compare two answers','[data-act="prompt"][data-value="2"]','#page .panel','Punch in to JSON',1.5);
    assert.match(await page.locator('#answers').innerText(),/json-core@0.1.0/);
    await shot('Original vs adapter',nav('evaluate'),'#answers .cols','Read both outputs, then move to Routing evaluation',3.0);
    assert.match(await page.locator('.eval-score').innerText(),/5\/6/);
    await shot('Test skill routing',nav('bars'),'.eval-score','Emphasize 5/6 and the one false activation',2.5);
    await shot('Benchmark results',page.getByRole('button',{name:'4B JSON · MLX',exact:true}),'#page .tabs','Slide along the benchmark tabs to MLX',1.6);
    assert.match(await page.locator('#page .panel').innerText(),/46\/48/);
    await shot('Three examples won',nav('road'),'#page .panel','Settle on the four scores and rollback note',3.2);
    await shot('Measured on M2 Max',act('see-run'),'#page .panel','Glide along the timing bar; cut to logo',2.5,'end');
    assert.deepEqual(failures,[]);
    fs.writeFileSync(path.join(folder,'path.json'),JSON.stringify(sequence,null,2)+'\n');
  } finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});

const { chromium } = require('playwright'); const path=require('path');
(async()=>{const [name,...ts]=process.argv.slice(2);const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+path.join(__dirname,name+'.html'));await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(300);await p.evaluate(()=>fixHeights());await p.waitForTimeout(500);
for(const t of ts){await p.evaluate(t=>render(t),parseFloat(t));await p.screenshot({path:`frames/${name}_${t}.png`});}
await b.close();})();

const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1587,height:1123},deviceScaleFactor:4961/1587});
await p.goto('file://'+__dirname+'/final.html');await p.waitForTimeout(800);
await p.screenshot({path:'TempoQ_Capstone_Poster.png'});
await p.pdf({path:'TempoQ_Capstone_Poster.pdf',width:'420mm',height:'297mm',printBackground:true,pageRanges:'1'});
await b.close()})();

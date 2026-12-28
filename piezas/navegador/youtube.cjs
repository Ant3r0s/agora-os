const {chromium}=require('./playwright-core');
const os=require('os'),path=require('path'),fs=require('fs');
const sleep=n=>new Promise(r=>setTimeout(r,n));
async function realFocus(page){const session=await ctx.newCDPSession(page);await session.send('Emulation.setFocusEmulationEnabled',{enabled:false});await session.detach();}
const test=process.argv.includes('--test');
const profile=path.join(os.homedir(),'.local','share','nimbo','chrome-video');
let ctx,videoTab;
async function execute(term,report){
 if(!ctx){
   fs.mkdirSync(profile,{recursive:true,mode:0o700});
   ctx=await require('./browser-real.cjs')(profile);
   ctx.on('close',()=>{ctx=null});
 }
 const previous=videoTab;
 const page=ctx.pages().find(p=>p.url()==='about:blank')||await ctx.newPage();
 videoTab=page;
 if(previous&&!previous.isClosed()&&previous.url().startsWith('https://www.youtube.com/watch?')){
  await previous.locator('#movie_player video').first().evaluate(v=>v.pause(),null,{timeout:1500}).catch(()=>{});
 }
 page.setDefaultTimeout(14000);
 await page.bringToFront();
 await realFocus(page);
 report('Abriendo YouTube en Chrome');
 await page.goto('https://www.youtube.com/results?search_query='+encodeURIComponent(term),{waitUntil:'domcontentloaded',timeout:33000});
 await realFocus(page);
 await sleep(1300);
 await require('./youtube-consent.cjs')(page,6000);
 report('Buscando el primer vídeo normal de «'+term+'»');
 const first=page.locator('ytd-video-renderer:visible a#video-title[href^="/watch?"]:visible').first();
 try{await first.waitFor({timeout:16000})}
 catch(e){
  throw Error('YouTube no mostró vídeos normales. Revisa si pide consentimiento, inicio de sesión o verificación.');
 }
 const u=new URL(await first.getAttribute('href'),page.url());
 const id=u.searchParams.get('v');
 if(u.origin!=='https://www.youtube.com'||!/^[-_A-Za-z0-9]{11}$/.test(id))throw Error('Resultado no válido.');
 const title=(await first.innerText()).trim().slice(0,145);
 report('Primer vídeo · '+title);
 await first.scrollIntoViewIfNeeded();await first.hover({timeout:5000});await sleep(750);await first.click();
 await page.waitForURL(x=>x.hostname==='www.youtube.com'&&x.searchParams.get('v')===id,{timeout:16000});
 await realFocus(page);
 const player=page.locator('#movie_player video').first();
 await player.waitFor({state:'attached'});
 let start=null;
 for(let i=0;i<64;i++){
  await sleep(1000);
  const a=await page.evaluate(()=>{
   const p=document.querySelector('#movie_player'),v=p?.querySelector('video');
   return {id:new URL(location.href).searchParams.get('v'),ad:p?.classList.contains('ad-showing'),t:v?.currentTime,paused:v?.paused,ready:v?.readyState,error:!!document.querySelector('.yt-playability-error-supported-renderers, ytd-player-error-message-renderer')};
  });
  if(a.id!==id)throw Error('Se cambió de vídeo durante la comprobación.');
  if(a.ad){start=null;continue}
  if(a.error)throw Error('YouTube bloqueó el reproductor. Revisa el aviso en Chrome.');
  if(a.paused&&i===2){await page.locator('#movie_player button.ytp-play-button').first().click({timeout:2000}).catch(()=>{});continue}
  if(a.ready>=2&&!a.paused){
   if(start===null)start=a.t;
   if(a.t-start>1.3)return 'Reproducción verificada · '+title+' · '+u.origin+'/watch?v='+id+' · '+start.toFixed(1)+' → '+a.t.toFixed(1)+' s';
  }
 }
 throw Error('Abrí el vídeo pero no pude verificar que avanzara la reproducción.');
}
if(test)(async()=>{try{console.log(await execute('jazz',console.log))}catch(e){console.error(e.message.slice(-440));process.exitCode=1}finally{await ctx?.close()}})();
if(!test){
 const readline=require('readline');
 const say=(type,text)=>process.stdout.write(JSON.stringify({type,text})+'\n');
 const input=readline.createInterface({input:process.stdin,terminal:false});
 (async()=>{
   for await (const line of input){
     try {
       const term=JSON.parse(line);
       if(typeof term!=='string'||term.length<1||term.length>180)throw Error('Indica una búsqueda de hasta 180 caracteres.');
       const done=await execute(term,t=>say('paso',t));
       say('ok',done);
     }catch(e){say('error',e.message.split('\n')[0].slice(0,200))}
   }
   if(ctx)await ctx.close().catch(()=>{});
 })();
}

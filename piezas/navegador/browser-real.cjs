// A real desktop Chrome window. The CDP connection preserves browser focus/fullscreen defaults.
const {chromium}=require(process.env.HOME+'/.local/share/nimbo/playwright-core');
const fs=require('fs'),path=require('path'),cp=require('child_process');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
module.exports=async function realBrowser(profile,options={}){
 fs.mkdirSync(profile,{recursive:true,mode:0o700});
 const active=path.join(profile,'DevToolsActivePort');
 // The helper exclusively owns this profile. A running instance is never attached implicitly.
 fs.rmSync(active,{force:true});
 const args=['--user-data-dir='+profile,'--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--ozone-platform=wayland','--no-first-run','--no-default-browser-check',...(options.muted?['--mute-audio']:[]),'about:blank'];
 const child=cp.spawn('/usr/bin/google-chrome-stable',args,{stdio:'ignore'});
 let endpoint,browser;
 for(let i=0;i<120;i++){
  if(child.exitCode!==null)throw Error('El perfil de vídeo ya está en uso o Chrome no pudo arrancar.');
  try{const [port,route]=fs.readFileSync(active,'utf8').trim().split('\n');if(/^\d+$/.test(port)&&route.startsWith('/devtools/browser/')){endpoint='ws://127.0.0.1:'+port+route;break}}catch{}
  await sleep(100);
 }
 if(!endpoint){child.kill('SIGTERM');throw Error('Chrome no publicó su interfaz local.');}
 try{browser=await chromium.connectOverCDP(endpoint,{noDefaults:true,timeout:12000});}
 catch(error){child.kill('SIGTERM');throw error}
 const context=browser.contexts()[0];let closed=false;
 context.close=async()=>{
  if(closed)return;closed=true;
  try{const session=await browser.newBrowserCDPSession();await session.send('Browser.close').catch(()=>{});}catch{}
  await browser.close().catch(()=>{});
  if(child.exitCode===null){await Promise.race([new Promise(r=>child.once('exit',r)),sleep(1800)]);if(child.exitCode===null)child.kill('SIGTERM');}
 };
 return context;
};

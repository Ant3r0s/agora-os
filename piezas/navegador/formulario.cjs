const {chromium}=require(require('os').homedir()+'/.local/share/nimbo/playwright-core');
const fs=require('fs');
const deny=/password|passcode|contrase|clave|clave|cuenta|c[oó]digo|credit|debit|banco|tarjeta|payment|card|iban|otp|cvc|cvv|secret|pin\b|token|login|user.?name|pasaporte|dni|captcha|firma|auth/i;
async function fill(page, args) {
 const {url,fields}=args;
 const origin=new URL(url).origin;
 const guard=()=>{if(new URL(page.url()).origin!==origin)throw Error('Cambió el sitio. Operación detenida.')};
 const tasks=[];
 for (const [label,value] of fields) {
  guard();
  let field=page.getByLabel(label,{exact:true});
  if(await field.count()===0)field=page.getByPlaceholder(label,{exact:true});
  if(await field.count()!==1 || !(await field.isVisible()) || !(await field.isEditable()))throw Error('Falta un campo editable único. Revisa las etiquetas.');
  const info=await field.evaluate(el=>[el.tagName,el.type,el.autocomplete,el.id,el.name,el.placeholder,el.getAttribute('aria-label'),...[...(el.labels||[])].map(v=>v.innerText)]);
  if(!['INPUT','TEXTAREA'].includes(info[0]) || !['textarea','text','search','email','tel','url'].includes(info[1]) || deny.test([label,...info].join(' ')))throw Error('Campo protegido o incompatible.');
  if(await field.inputValue())throw Error('Ya hay datos. No los sustituyo.');
  tasks.push([await field.elementHandle(),value]);
 }
 if(new Set(await Promise.all(tasks.map(([el])=>el.evaluate(n=>Array.from(document.querySelectorAll('input,textarea')).indexOf(n))))).size!==tasks.length)throw Error('Campos repetidos.');
 for (const [el,value] of tasks){
  guard();
  if(await el.inputValue() || !await el.evaluate(n=>n.isConnected && ['textarea','text','search','email','tel','url'].includes(n.type)))throw Error('Cambió el formulario.');
  await el.fill(value,{timeout:5000});
  guard();
 }
 for(const [el,value] of tasks)if(await el.inputValue()!==value)throw Error('El sitio modificó un valor.');
 return tasks.length;
}
async function main(){
 const args=JSON.parse(fs.readFileSync(0,'utf8'));
 const u=new URL(args.url);
 if(u.protocol!=='https:'||u.username||u.password)throw Error('URL inválida');
 const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome-stable',headless:false,chromiumSandbox:true,args:['--ozone-platform=wayland']});
 try {
  const page=await browser.newPage({acceptDownloads:false,locale:'es-ES'});
  await page.goto(args.url,{waitUntil:'domcontentloaded',timeout:30000});
  const n=await fill(page,args);
  console.log('Verificados '+n+' campos. Revisa en Chrome. Nimbo no ha pulsado Enviar.');
  await page.waitForEvent('close',{timeout:0});
 } finally {await browser.close()}
}
module.exports={fill};
if(require.main===module)main().catch(e=>{console.log('Se detuvo el formulario. Comprueba el sitio y las etiquetas. Puede haber campos parcialmente rellenados.');process.exitCode=1});

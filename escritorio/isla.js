// Le dice a la isla en qué pantalla está la ventana con la que trabajas (los avisos salen ahí) y qué hay a pantalla completa (modo cine).
let before='',seen='',hand=null,last=0;
const inside=(p,g)=>p.x>=g.x&&p.x<g.x+g.width&&p.y>=g.y&&p.y<g.y+g.height;
const say=(...a)=>callDBus('org.nimbo.Isla','/Isla','org.nimbo.Isla',...a);
const spot=o=>[Math.round(o.geometry.x),Math.round(o.geometry.y)];
function tell(){
 const w=workspace.activeWindow,o=w&&w.output;
 if(!o)return;
 const full=!!w.fullScreen,at=spot(o)+','+full;
 if(at===before)return;
 before=at;
 say('Foco',...spot(o),full);
}
function shown(w){
 if(w.minimized||w.hidden||!w.output)return false;
 const d=typeof workspace.currentDesktopForScreen==='function'?workspace.currentDesktopForScreen(w.output):workspace.currentDesktop;
 return w.onAllDesktops||!d||w.desktops.some(x=>x.id===d.id);
}
/* A pantalla completa y a la vista: si le has puesto otra ventana delante, ya no la estás viendo. */
function films(gone){
 const all=workspace.stackingOrder.filter(w=>w&&w!==gone&&!w.deleted&&w.normalWindow&&(String(w.desktopFileName)==='nimbo-centro'?!['nimbo-asoma','nimbo-bandeja'].includes(String(w.caption)):!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher))&&shown(w));
 return all.filter((w,k)=>w.fullScreen&&!all.slice(k+1).some(o=>o.output===w.output));
}
function cinema(gone){
 const a=workspace.activeWindow,rows=films(gone).map(w=>({id:String(w.internalId),pid:w.pid,app:String(w.desktopFileName||w.resourceClass),x:spot(w.output)[0],y:spot(w.output)[1]}));
 const text=JSON.stringify({llenas:rows,activa:a&&a.normalWindow&&a.output?spot(a.output):null});
 watching=rows.length>0&&workspace.screens.length>1;
 if(text===seen||(!rows.length&&seen===''))return;
 seen=rows.length?text:'';
 say('Llenas',text);
}
let watching=false;
/* El ratón solo se mira con algo a pantalla completa y dos pantallas: al cambiar de una a otra, o una vez por segundo. */
workspace.cursorPosChanged.connect(()=>{
 if(!watching)return;
 const p=workspace.cursorPos,now=Date.now();
 if(hand&&now-last<1000&&inside(p,hand))return;
 const o=workspace.screens.find(s=>inside(p,s.geometry));
 if(!o)return;
 hand={x:o.geometry.x,y:o.geometry.y,width:o.geometry.width,height:o.geometry.height};last=now;
 say('Raton',...spot(o));
});
function watch(w){
 if(!w)return;
 for(const s of ['outputChanged','fullScreenChanged'])if(w[s]&&w[s].connect)w[s].connect(()=>{if(w===workspace.activeWindow)tell();cinema();});
 for(const s of ['minimizedChanged','desktopsChanged'])if(w[s]&&w[s].connect)w[s].connect(()=>cinema());
}
workspace.windowList().forEach(watch);
workspace.windowAdded.connect(w=>{watch(w);cinema();});
workspace.windowRemoved.connect(w=>cinema(w));      // todavía sale en la lista: se descuenta
workspace.windowActivated.connect(()=>{tell();cinema();});
workspace.currentDesktopChanged.connect(()=>cinema());
workspace.screensChanged.connect(()=>{before='';seen='-';tell();cinema();});
tell();cinema();

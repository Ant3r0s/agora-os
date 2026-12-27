// Los muñecos y paneles también son «ventanas» para KWin; aquí solo cuentan las aplicaciones.
function real(w){return (w.normalWindow||w.dialog)&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&!['nimbo-vista','nimbo-rotulo'].includes(String(w.caption));}
function refresh(){callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Rescan');}
if(workspace.windowAdded)workspace.windowAdded.connect(w=>{if(!w||real(w))refresh();});
if(workspace.windowRemoved)workspace.windowRemoved.connect(w=>{if(w&&!real(w))return;if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeClosed',String(w.internalId));refresh();});
refresh();

// En qué pantalla está el ratón: la otra, si nadie la usa, se despeja. Se dice al cruzar y, si se mueve, cada cinco segundos.
let floor=null,trod=0;
function tread(){
 if(floor===false)return;
 const p=workspace.cursorPos,now=Date.now();
 if(floor&&now-trod<5000&&p.x>=floor.x&&p.x<floor.x+floor.w&&p.y>=floor.y&&p.y<floor.y+floor.h)return;
 if(workspace.screens.length<2){floor=false;return;}
 const o=workspace.screens.find(s=>{const g=s.geometry;return p.x>=g.x&&p.x<g.x+g.width&&p.y>=g.y&&p.y<g.y+g.height;});
 if(!o)return;
 const g=o.geometry;floor={x:g.x,y:g.y,w:g.width,h:g.height};trod=now;
 callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Pisa',String(o.name));
}
if(workspace.cursorPosChanged)workspace.cursorPosChanged.connect(tread);
if(workspace.screensChanged)workspace.screensChanged.connect(()=>{floor=null;});
tread();

if(workspace.windowActivated)workspace.windowActivated.connect(w=>{if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','ObservedActivation',String(w.internalId));});

// Lo que antes se averiguaba preguntando cada dos segundos.
function watch(w){
 if(!w||!real(w)||String(w.desktopFileName)==='nimbo-centro')return;
 for(const s of ['minimizedChanged','fullScreenChanged','maximizedChanged'])if(w[s]&&w[s].connect)w[s].connect(refresh);
 // Cambiarla de pantalla (Meta+Mayús+flecha, o arrastrándola) es una orden tuya: Ágora la acepta en vez de devolverla.
 const moved=()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeMoved',String(w.internalId),w.output?String(w.output.name):'');
 if(w.outputChanged)w.outputChanged.connect(()=>{if(!w.move)moved();});
 if(w.interactiveMoveResizeStarted)w.interactiveMoveResizeStarted.connect(()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeMoved',String(w.internalId),''));
 if(w.interactiveMoveResizeFinished)w.interactiveMoveResizeFinished.connect(moved);
 if(w.captionChanged)w.captionChanged.connect(()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeTitle',String(w.internalId),String(w.caption)));
}
workspace.windowList().forEach(watch);
if(workspace.windowAdded)workspace.windowAdded.connect(watch);

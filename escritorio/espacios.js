// Los muñecos y paneles también son «ventanas» para KWin; aquí solo cuentan las aplicaciones.
function real(w){return (w.normalWindow||w.dialog)&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&!['nimbo-vista','nimbo-rotulo'].includes(String(w.caption));}
function refresh(){callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Rescan');}
if(workspace.windowAdded)workspace.windowAdded.connect(w=>{if(!w||real(w))refresh();});
if(workspace.windowRemoved)workspace.windowRemoved.connect(w=>{if(w&&!real(w))return;if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeClosed',String(w.internalId));refresh();});
refresh();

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

// Los muñecos y paneles también son «ventanas» para KWin; aquí solo cuentan las aplicaciones.
function real(w){return (w.normalWindow||w.dialog)&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher);}
function refresh(){callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Rescan');}
if(workspace.windowAdded)workspace.windowAdded.connect(w=>{if(!w||real(w))refresh();});
if(workspace.windowRemoved)workspace.windowRemoved.connect(w=>{if(w&&!real(w))return;if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeClosed',String(w.internalId));refresh();});
refresh();

if(workspace.windowActivated)workspace.windowActivated.connect(w=>{if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','ObservedActivation',String(w.internalId));});

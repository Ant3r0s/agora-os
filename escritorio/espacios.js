function refresh(){callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Rescan');}
if(workspace.windowAdded)workspace.windowAdded.connect(refresh);
if(workspace.windowRemoved)workspace.windowRemoved.connect(w=>{if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeClosed',String(w.internalId));refresh();});
refresh();

if(workspace.windowActivated)workspace.windowActivated.connect(w=>{if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','ObservedActivation',String(w.internalId));});

function refresh(){callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Rescan');}
if(workspace.windowAdded)workspace.windowAdded.connect(w=>{if(!w||w.normalWindow||w.dialog)refresh();});
if(workspace.windowRemoved)workspace.windowRemoved.connect(w=>{if(w&&!w.normalWindow&&!w.dialog)return;if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','NativeClosed',String(w.internalId));refresh();});
refresh();

if(workspace.windowActivated)workspace.windowActivated.connect(w=>{if(w)callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','ObservedActivation',String(w.internalId));});

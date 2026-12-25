// Le dice a la isla en qué pantalla está la ventana con la que trabajas. Los avisos salen ahí.
let before='';
function tell(){
 const w=workspace.activeWindow,o=w&&w.output;
 if(!o)return;
 const at=o.geometry.x+','+o.geometry.y;
 if(at===before)return;
 before=at;
 callDBus('org.nimbo.Isla','/Isla','org.nimbo.Isla','Foco',Math.round(o.geometry.x),Math.round(o.geometry.y));
}
function watch(w){if(w&&w.outputChanged)w.outputChanged.connect(()=>{if(w===workspace.activeWindow)tell();});}
workspace.windowList().forEach(watch);
workspace.windowAdded.connect(watch);
workspace.windowActivated.connect(tell);
workspace.screensChanged.connect(()=>{before='';tell();});
tell();

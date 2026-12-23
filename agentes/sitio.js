// Solo categoría, geometría, pantalla completa y si hay alguna ventana de Nimbo abierta. Nunca títulos ni contenido.
let previous = "";
const NIMBO_APPS = new Set(["taller-voz","nimbo-piloto","taller-rueda","taller-agentes","taller-cuaderno"]);
function send() {
    const boxes = [];
    let nimboOpen = false;
    for (const w of workspace.windowList()) {
        if(String(w.desktopFileName)==='nimbo-centro')continue;
        if (w.skipTaskbar && w.skipPager && w.skipSwitcher) continue;
        if (!w.minimized && !w.hidden && NIMBO_APPS.has(String(w.desktopFileName||"").toLowerCase())) nimboOpen = true;
        if ((!w.normalWindow && !w.dialog && !w.fullScreen) || w.minimized || w.hidden || !w.output) continue;
        if (!w.onAllDesktops && !w.desktops.includes(workspace.currentDesktopForScreen(w.output))) continue;
        if (w.activities.length && !w.activities.includes(workspace.currentActivity)) continue;
        const g=w.frameGeometry;
        if(g.width>120 && g.height>64) boxes.push([g.x,g.y,g.width,g.height,!!w.fullScreen]);
    }
    const active=workspace.activeWindow;
    const app=String(active?.resourceClass||'').toLowerCase();
    let category='otra aplicación';
    for (const [pattern,name] of [
        [/keepass|password|bitwarden|pinentry|polkit|authenticat|wallet/,'silencio'],
        [/chrom|firefox|brave|vivaldi|librewolf|opera/,'navegación web'],
        [/code|idea|kate|konsole|terminal|pycharm|codex|vim/,'programación'],
        [/dolphin|thunar|nautilus/,'archivos'],[/spotify|elisa|strawberry|audacious/,'música'],
        [/vlc|mpv|haruna/,'vídeo'],[/inkscape|gimp|krita|blender/,'diseño'],
        [/okular|calibre|evince/,'lectura'],[/libreoffice|onlyoffice|soffice/,'documentos'],
        [/telegram|discord|signal|slack|chatgpt/,'chat'],[/plasmashell|^$/,'escritorio']]) {
        if(pattern.test(app)){category=name;break;}
    }
    const s=JSON.stringify([boxes,category,nimboOpen]);
    if(s!==previous) {
        previous=s;
        callDBus("org.nimbo.Sitio","/Sitio","org.nimbo.Sitio","Update",s);
    }
}
function observe(w) {
    if (!w.normalWindow && !w.dialog && !w.fullScreen) return;
    for(const sig of ['frameGeometryChanged','minimizedChanged','fullScreenChanged','desktopsChanged','activitiesChanged','hiddenChanged']) {
        if (w[sig] && w[sig].connect) w[sig].connect(send);
    }
}
for(const w of workspace.windowList())observe(w);
workspace.windowAdded.connect(w=>{observe(w);send();});
workspace.windowRemoved.connect(send);
for(const sig of ['windowActivated','currentDesktopChanged','currentActivityChanged','screensChanged','showingDesktopChanged']) {
    if(workspace[sig] && workspace[sig].connect)workspace[sig].connect(send);
}
send();

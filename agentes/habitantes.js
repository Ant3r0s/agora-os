// Geometría de las ventanas visibles, de abajo arriba. Nunca títulos ni contenido.
let last = "";
function send() {
    const boxes = [];
    for (const w of workspace.stackingOrder) {
        if (String(w.desktopFileName) === 'nimbo-centro') continue;
        if (w.skipTaskbar && w.skipPager && w.skipSwitcher) continue;
        if ((!w.normalWindow && !w.dialog && !w.fullScreen) || w.minimized || w.hidden || !w.output) continue;
        if (!w.onAllDesktops && !w.desktops.includes(workspace.currentDesktopForScreen(w.output))) continue;
        if (w.activities.length && !w.activities.includes(workspace.currentActivity)) continue;
        const g = w.frameGeometry;
        if (g.width > 120 && g.height > 64) boxes.push([Math.round(g.x), Math.round(g.y), Math.round(g.width), Math.round(g.height), !!w.fullScreen]);
    }
    const s = JSON.stringify(boxes);
    if (s !== last) { last = s; callDBus("org.nimbo.Habitantes", "/Habitantes", "org.nimbo.Habitantes", "Ventanas", s); }
}
function observe(w) {
    if (!w.normalWindow && !w.dialog && !w.fullScreen) return;
    for (const sig of ['frameGeometryChanged', 'minimizedChanged', 'fullScreenChanged', 'desktopsChanged', 'hiddenChanged'])
        if (w[sig] && w[sig].connect) w[sig].connect(send);
}
for (const w of workspace.windowList()) observe(w);
workspace.windowAdded.connect(w => { observe(w); send(); });
workspace.windowRemoved.connect(send);
for (const sig of ['windowActivated', 'currentDesktopChanged', 'currentActivityChanged', 'screensChanged', 'stackingOrderChanged'])
    if (workspace[sig] && workspace[sig].connect) workspace[sig].connect(send);
send();

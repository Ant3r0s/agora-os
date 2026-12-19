/* Native panels retain their applets and normal dodge behavior. In fullscreen
 * the ordinary panel edge is blocked, so reveal only the touched panel. */
const panelIds = {"eDP-1": 290, "HDMI-A-1": 260};
const threshold = 3;
let exposed = null;
const hide = new QTimer();
hide.singleShot = true;
hide.interval = 220;

function mode(id, visibility) {
    callDBus("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell", "evaluateScript",
             "const p=panels().find(p=>p.id===" + id + "); if(p) p.hiding=" + JSON.stringify(visibility));
}

function within(point, geometry, margin) {
    return point.x >= geometry.x - margin && point.x < geometry.x + geometry.width + margin
        && point.y >= geometry.y - margin && point.y < geometry.y + geometry.height + margin;
}

function overPanelOrPopup(point) {
    if (!exposed) return false;
    const windows = workspace.windowList();
    const dock = windows.find(w => w.dock && w.output && w.output.name === exposed.output);
    if (dock && within(point,dock.frameGeometry,8)) return true;
    return windows.some(w => w.appletPopup && !w.hidden && w.output && w.output.name === exposed.output
        && String(w.resourceClass) === "plasmashell" && within(point,w.frameGeometry,8));
}

function restore() {
    if (!exposed) return;
    if (overPanelOrPopup(workspace.cursorPos)) return;
    mode(exposed.id, "dodgewindows");
    exposed = null;
}

function pointerMoved() {
    const point = workspace.cursorPos;
    if (exposed) {
        if (overPanelOrPopup(point)) hide.stop();
        else if (!hide.active) hide.start();
        return;
    }
    const output = workspace.screenAt(point);
    if (!output) return;
    const id = panelIds[output.name];
    if (!id) return;
    const area = output.geometry;
    if (point.y < area.y + area.height - threshold) return;
    const windows = workspace.windowList();
    const panel = windows.find(w => w.dock && w.output === output && String(w.resourceClass) === "plasmashell");
    if (!panel || !within(point,panel.frameGeometry,3) || panel.layer <= 5) return;
    const desk = workspace.currentDesktopForScreen(output);
    if (!windows.some(w => w.normalWindow && w.output === output && w.fullScreen
        && !w.minimized && !w.hidden && (w.onAllDesktops || w.desktops.includes(desk))
        && (!w.activities.length || w.activities.includes(workspace.currentActivity)))) return;
    exposed = {id, output: output.name};
    mode(id, "windowsgobelow");
}

hide.timeout.connect(restore);
workspace.cursorPosChanged.connect(pointerMoved);
workspace.screensChanged.connect(() => {
    if (exposed && !workspace.screens.some(s => s.name === exposed.output)) {
        mode(exposed.id, "dodgewindows");
        exposed = null;
        hide.stop();
    }
});

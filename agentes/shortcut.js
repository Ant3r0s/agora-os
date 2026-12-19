registerShortcut("TallerVoice", "Nimbo: escuchar", "Meta+Alt+V", () => {
    callDBus("org.freedesktop.systemd1", "/org/freedesktop/systemd1",
             "org.freedesktop.systemd1.Manager", "StartUnit", "taller-hablar.service", "replace");
});

registerShortcut("TallerWheel", "Nimbo: Órbita", "Meta+Alt+W", () => {
    callDBus("org.freedesktop.systemd1", "/org/freedesktop/systemd1",
             "org.freedesktop.systemd1.Manager", "StartUnit", "taller-rueda.service", "replace");
});

function placeWheel(window, activate) {
    if (String(window.desktopFileName || window.resourceClass).toLowerCase() !== "taller-rueda") return;
    const screen = workspace.screens.find(s => s.name.startsWith("HDMI")) || workspace.screens.find(s => s.name.startsWith("eDP")) || workspace.activeScreen;
    if (!screen) return;
    const area = screen.geometry;
    const compact = area.height < 870;
    const width = Math.min(400, area.width - 32);
    const height = 272;
    const x = area.x + Math.floor((area.width - width - 6)/16)*16;
    const y = area.y + Math.min(compact ? 400 : 432, area.height - height - 64);
    if (window.output !== screen) workspace.sendClientToScreen(window, screen);
    if (activate) window.desktops = [workspace.currentDesktopForScreen(screen)];
    window.skipTaskbar = true;
    window.keepAbove = true;
    const frame = workspace.clientArea(KWin.MaximizeArea, screen, workspace.currentDesktopForScreen(screen));
    frame.x = x; frame.y = y; frame.width = width; frame.height = height;
    window.frameGeometry = frame;
    if (activate) workspace.activeWindow = window;
}
workspace.windowAdded.connect(w => placeWheel(w,true));
function realignWheel() { for (const w of workspace.windowList()) placeWheel(w,false); }
workspace.screensChanged.connect(realignWheel);
realignWheel();

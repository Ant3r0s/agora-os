const laptop = panels().find(panel => panel.id === 290);
const external = panels().find(panel => panel.id === 260);
if (!laptop) throw new Error("No se encontró la barra del portátil.");
const dual = screenCount > 1 && external && external.screen >= 0 && external.screen !== laptop.screen;

const metrics = ["cpu", "memory", "net", "diskactivity", "diskusage"]
    .map(name => "org.kde.plasma.systemmonitor." + name);

function findWidget(area, type) {
    return area.widgets().find(widget => widget.type === type);
}

function ensureApplet(panel, type, wanted, index) {
    const current = findWidget(panel, type);
    if (!wanted) {
        if (current) current.remove();
        return;
    }
    if (!current) {
        const widget = panel.addWidget(type);
        if (!widget) throw new Error("No se pudo cargar " + type);
        widget.index = index;
    }
}

for (const type of metrics) {
    const tray = findWidget(laptop, "org.kde.plasma.systemtray");
    ensureApplet(laptop, type, !dual, tray ? tray.index : laptop.widgets().length);
}
ensureApplet(laptop, "org.kde.plasma.battery", !dual, laptop.widgets().length - 1);

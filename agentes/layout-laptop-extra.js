const laptop = panels().find(panel => panel.id === 290);
const external = panels().find(panel => panel.id === 260);
if (!laptop) throw new Error("No se encontró la barra del portátil.");
const dual = screenCount > 1 && external && external.screen >= 0 && external.screen !== laptop.screen;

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

ensureApplet(laptop, "com.taller.mesa", !dual, 4);
ensureApplet(laptop, "com.taller.containers", !dual, 3);

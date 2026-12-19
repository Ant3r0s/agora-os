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

// No tocar laptop.height: leer o escribir esa propiedad desde evaluateScript
// crashea plasmashell (SIGSEGV en KConfigGroup::readEntry) en Plasma 6.8.4.
// Bug del motor de scripting, no de esta lógica — ver taller-display.
ensureApplet(laptop, "com.taller.menu", true, 0);
ensureApplet(laptop, "com.taller.desks.portatil", true, 1);
ensureApplet(laptop, "com.taller.shelf.pc", Boolean(dual), 2);
ensureApplet(laptop, "com.taller.shelf.solo", !dual, 2);

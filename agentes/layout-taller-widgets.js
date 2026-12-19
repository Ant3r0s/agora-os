const laptopPanel = panels().find(panel => panel.id === 290);
const hdmiPanel = panels().find(panel => panel.id === 260);
if (!laptopPanel) throw new Error("No se encontró la barra del portátil.");
const dual = screenCount > 1 && hdmiPanel && hdmiPanel.screen >= 0 && hdmiPanel.screen !== laptopPanel.screen;
const targetScreen = dual ? hdmiPanel.screen : laptopPanel.screen;
const target = desktops().find(desktop => desktop.screen === targetScreen);
if (!target) throw new Error("No se encontró el escritorio del Taller.");
const screen = screenGeometry(targetScreen);
const compact = screen.height < 870;
const width = Math.min(400, screen.width - 32);
const columnX = Math.floor((screen.width - width - 6) / 16) * 16;
const topY = compact ? 16 : 32;
const widgets = {
    vivo: {plugin:"org.nimbo.vivo", retired:true},
    cuaderno: {plugin:"com.taller.cuaderno", retired:true},
    mesa: {plugin:"com.taller.mesa",legacy:"com.taller.agents",retired:true},
    orbita:{plugin:"org.nimbo.orbita", retired:true}
};

function instances(card) {
    const found = [];
    for (const desktop of desktops()) {
        for (const widget of desktop.widgets()) {
            if (widget.type === card.plugin || widget.type === card.legacy) found.push({desktop, widget});
        }
    }
    return found;
}

function closeToLayout(item, card) {
    if (item.desktop.id !== target.id || item.widget.type !== card.plugin) return false;
    const g = item.widget.geometry;
    return Math.abs(g.x - card.x) <= 16 && Math.abs(g.y - card.y) <= 8
        && Math.abs(g.width - card.width) <= 16 && Math.abs(g.height - card.height) <= 16;
}

if (widgetPhase === "status") {
    const ok = Object.values(widgets).every(card => {
        const matching = instances(card);
        return card.retired ? matching.length===0 : matching.length === 1 && closeToLayout(matching[0], card);
    });
    print((dual ? "HDMI + portátil" : "solo portátil") + "|" + (ok ? "ok" : "recolocar"));
} else {
    const [operation, key] = widgetPhase.split("-");
    const card = widgets[key];
    if (!card) throw new Error("Widget de Taller desconocido.");
    const matching = instances(card);
    if (operation === "retirar") {
        const keep = !card.retired && matching.find(item => closeToLayout(item, card));
        for (const item of matching) {
            if (!keep || item.widget.id !== keep.widget.id) item.widget.remove();
        }
    } else if (operation === "colocar" && !matching.some(item => item.desktop.id === target.id)) {
        const widget = target.addWidget(card.plugin, card.x, card.y, card.width, card.height);
        if (!widget) throw new Error("No se pudo colocar " + card.plugin);
        widget.geometry = QRectF(card.x, card.y, card.width, card.height);
    }
}

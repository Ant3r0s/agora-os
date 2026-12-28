const plugin = "com.taller.cuaderno";
for (const desktop of desktops()) {
    if (desktop.screen < 0 || desktop.screen >= screenCount) continue;
    const existing = desktop.widgets().find(widget => widget.type === plugin);
    if (existing) {
        print(JSON.stringify({screen: desktop.screen, widget: existing.id}));
        continue;
    }
    const width = 300;
    const height = 100;
    const x = 26;
    const y = 80;
    const widget = desktop.addWidget(plugin, x, y, width, height);
    if (!widget) throw new Error("No se pudo colocar el Cuaderno del Taller.");
    widget.geometry = QRectF(x, y, width, height);
    print(JSON.stringify({screen: desktop.screen, widget: widget.id}));
}

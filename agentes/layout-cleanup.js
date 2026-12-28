const laptop = panels().find(panel => panel.id === 290);
const external = panels().find(panel => panel.id === 260);
if (!laptop) throw new Error("No se encontró la barra del portátil.");

const oldWidgets = ["com.neon.launcher", "com.neon.city.indicator", "com.neon.dockerstatus", "org.kde.plasma.kickoff",
    "org.kde.plasma.pager", "com.taller.desks"];

function findWidget(area, type) {
    return area.widgets().find(widget => widget.type === type);
}

function clearDuplicatedPins(panel) {
    const widget = findWidget(panel, "org.kde.plasma.icontasks");
    if (!widget) throw new Error("Falta el gestor de tareas de la barra " + panel.id);
    widget.currentConfigGroup = ["General"];
    const current = widget.readConfig("launchers", "").split(",").filter(Boolean);
    const managed = /^(applications:)?(?:taller-[\w-]+|Alacritty|org\.kde\.dolphin|google-chrome|chatgpt|kdesystemsettings)\.desktop$/;
    const launchers = current.filter(item => !item.includes("neon-") && !managed.test(item)).join(",");
    if (launchers !== current.join(",")) {
        widget.writeConfig("launchers", launchers);
        widget.reloadConfig();
    }
}

for (const panel of [laptop, external].filter(Boolean)) {
    for (const widget of panel.widgets()) {
        if (oldWidgets.includes(widget.type)) widget.remove();
    }
    clearDuplicatedPins(panel);
}

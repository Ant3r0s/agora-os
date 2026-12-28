const base = "file://" + userDataPath() + "/.local/share/wallpapers/Nimbo/";
const laptop = panels().find(panel => panel.id === 290);
const external = panels().find(panel => panel.id === 260);
if (!laptop) throw new Error("No se encontró la barra del portátil.");
const dual = screenCount > 1 && external && external.screen >= 0 && external.screen !== laptop.screen;

function wallpaper(desktop, image) {
    desktop.wallpaperPlugin = "org.kde.image";
    desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    if (desktop.readConfig("Image", "") !== image) {
        desktop.writeConfig("Image", image);
        desktop.writeConfig("PreviewImage", image);
        desktop.writeConfig("FillMode", 2);
        desktop.reloadConfig();
    }
}

for (const desktop of desktops()) {
    for (const legacy of desktop.widgets().filter(w => w.type === "com.neon.city")) legacy.remove();
    if (desktop.screen === laptop.screen) {
        wallpaper(desktop, base + (dual ? "portatil.jpg" : "solo.jpg"));
    } else if (dual && desktop.screen === external.screen) {
        if (desktop.wallpaperPlugin !== "org.nimbo.cielo") desktop.wallpaperPlugin = "org.nimbo.cielo";
    }
}

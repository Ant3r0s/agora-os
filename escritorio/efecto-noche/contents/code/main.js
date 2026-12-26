// Baja lo muy blanco de cada ventana, sin mirar qué hay dentro. Las de fotos, vídeo y dibujo, los juegos y lo que esté a pantalla completa se quedan como son.
"use strict";
const SHADER = effect.addFragmentShader(Effect.MapTexture, "noche.frag");
const LEAVE = /nimbo-centro|nimbo\.visor|nimbo\.fotos|nimbo\.pizarra|steam|gamescope|gimp|krita|inkscape|blender|darktable|digikam|gwenview|kdenlive|obs|vlc|mpv|haruna|dragon|spectacle|plasmashell|krunner|ksplash|kscreenlocker/i;

function fits(w) {
    return (w.normalWindow || w.dialog) && !w.fullScreen && !w.skipSwitcher && !w.deleted && !LEAVE.test(String(w.windowClass));
}
function calm(w) {
    if (w.agoraNoche || !fits(w)) return;
    w.agoraNoche = set({ window: w, duration: animationTime(700), keepAlive: false, animations: [{ type: Effect.Shader, fragmentShader: SHADER, from: 0.0, to: 1.0 }] });
}
function free(w) {
    if (!w.agoraNoche) return;
    cancel(w.agoraNoche);
    delete w.agoraNoche;
}
function meet(w) {
    w.windowFullScreenChanged.connect(() => fits(w) ? calm(w) : free(w));
    calm(w);
}
effects.windowAdded.connect(meet);
effects.windowClosed.connect(free);
effects.stackingOrder.forEach(meet);

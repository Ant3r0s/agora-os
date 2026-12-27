/* Lo que hay detrás de Ágora, por si la apartas: la misma vidriera. La pantalla 0 es la principal. */
const walls=FONDOS;
for(const d of desktops()){
    if(d.screen<0||!walls.length)continue;
    const image=walls[Math.min(d.screen,walls.length-1)];
    if(d.wallpaperPlugin!=='org.kde.image')d.wallpaperPlugin='org.kde.image';
    d.currentConfigGroup=['Wallpaper','org.kde.image','General'];
    if(d.readConfig('Image','')!==image){d.writeConfig('Image',image);d.writeConfig('PreviewImage',image);d.writeConfig('FillMode',2);d.reloadConfig();}
}

const base='file:///home/david/.local/share/nimbo-centro/assets/';
for(const d of desktops()){
    /* La pantalla 0 es la principal: la ciudad. Las demás, la bahía. */
    const image=base+(d.screen>0?'vitral-bahia.png':screenGeometry(d.screen).height>800?'vitral-1080.png':'vitral-768.png');
    if(d.wallpaperPlugin!=='org.kde.image')d.wallpaperPlugin='org.kde.image';
    d.currentConfigGroup=['Wallpaper','org.kde.image','General'];
    if(d.readConfig('Image','')!==image){d.writeConfig('Image',image);d.writeConfig('PreviewImage',image);d.writeConfig('FillMode',2);d.reloadConfig();}
}

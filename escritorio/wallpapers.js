const base='file:///home/david/.local/share/nimbo-centro/assets/';
const dual=screenCount>1;
const screens=[];
for(let i=0;i<screenCount;i++){const g=screenGeometry(i);screens.push({i,width:g.width,height:g.height});}
const laptop=screens.reduce((a,b)=>a.width*a.height<b.width*b.height?a:b);
for(const d of desktops()){
    const image=base+(!dual?'glass-solo.png':d.screen!==laptop.i?'glass-hdmi.png':'glass-portatil.png');
    if(d.wallpaperPlugin!=='org.kde.image')d.wallpaperPlugin='org.kde.image';
    d.currentConfigGroup=['Wallpaper','org.kde.image','General'];
    if(d.readConfig('Image','')!==image){d.writeConfig('Image',image);d.writeConfig('PreviewImage',image);d.writeConfig('FillMode',2);d.reloadConfig();}
}

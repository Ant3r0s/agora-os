const {app,BrowserWindow}=require('electron');
app.setDesktopName('org.prueba.Claude.desktop');
app.whenReady().then(()=>{const w=new BrowserWindow({width:900,height:600,title:'Electron',titleBarStyle:'hidden',titleBarOverlay:{color:'#ffffff',symbolColor:'#333333',height:44}});
w.loadURL('data:text/html,'+encodeURIComponent('<title>Electron</title><body style="margin:0;font:16px sans-serif"><div style="-webkit-app-region:drag;height:44px;background:%23eee;padding:12px;box-sizing:border-box">Cabecera propia</div><p>Hola</p>'.replace('%23','#')));});

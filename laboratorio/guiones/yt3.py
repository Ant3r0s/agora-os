import sys,os,time,json
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
import faulthandler;faulthandler.enable()
import navegador as N
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app=QApplication(['n']);app.setApplicationName('Navegador');app.setQuitOnLastWindowClosed(False);N.vitral.install(app)
log=[];old=N.Pagina.javaScriptConsoleMessage
def con(s,l,m,n,src):log.append(m[:200]);old(s,l,m,n,src)
N.Pagina.javaScriptConsoleMessage=con
sh=N.Programa(app);sh.shield.on=os.environ.get('P')!='sin'
ids=(os.environ.get('Q') or 'dQw4w9WgXcQ,kJQP7kiw5Fk,9bZkp7q19f0').split(',')
w=sh.open(['https://www.youtube.com/watch?v='+ids[0]]);w.resize(1200,720)
def js(code,world=0):
    out=[];w.tab.view.page().runJavaScript(code,world,out.append);t=time.time()
    while not out and time.time()-t<4:QTest.qWait(40)
    return out[0] if out else None
T0=time.time()
ST='''(()=>{try{const p=document.querySelector('#movie_player')||document.querySelector('.html5-video-player');if(!p)return 'sin reproductor';const r=p.getPlayerResponse?p.getPlayerResponse():null,v=p.querySelector('video');return JSON.stringify({id:location.search.slice(3,14),st:p.getPlayerState&&p.getPlayerState(),play:r&&r.playabilityStatus&&[r.playabilityStatus.status,r.playabilityStatus.reason],ads:r&&r.adPlacements?r.adPlacements.length:0,ad:p.classList.contains('ad-showing'),v:v&&[Math.round(v.currentTime*10)/10,Math.round(v.duration||0),v.readyState,v.networkState,v.error&&v.error.message],err:(p.querySelector('.ytp-error')||{}).innerText})}catch(e){return String(e)}})()'''
def reject():return js('''(()=>{const b=[...document.querySelectorAll('button')].find(b=>/rechazar todo|reject all/i.test(b.innerText+' '+b.ariaLabel));if(b){b.click();return b.innerText}return null})()''')
QTest.qWait(5000);print('rechaza',reject());QTest.qWait(3500)
for n in range(3):
    print(n,'escudo',sh.shield.guards(w.tab.url),'pide',w.band.isVisible())
    js("(()=>{const e=document.querySelector('.html5-video-player');const d=document.createElement('div');d.className='ytp-error';d.style.cssText='position:absolute;top:0;left:0;width:200px;height:80px;z-index:9999';d.innerText='Se ha producido un error de prueba';e.appendChild(d)})()")
    QTest.qWait(1200);print('  dice',[a[0] for a in w.waiting]);QTest.qWait(6500 if n<2 else 300)
w.waiting=[];w.tab.view.reload();QTest.qWait(6000);js("document.querySelector('#movie_player').playVideo()")
from PyQt6.QtCore import QPoint
c=w.tab.view.focusProxy() or w.tab.view;'"paus":true' in str(js(ST)) and QTest.mouseClick(c,Qt.MouseButton.LeftButton,pos=QPoint(400,280));QTest.qWait(6500)
print((N.motor.STORE/'fallos.jsonl').read_text(),'tries',w.tab.tries);sys.stdout.flush();os._exit(0)

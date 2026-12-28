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
QTest.qWait(5000);print('rechaza',reject());QTest.qWait(2500)
from PyQt6.QtCore import QPoint
def click(x,y):
    v=w.tab.view;c=v.focusProxy() or v
    QTest.mouseMove(c,QPoint(x,y));QTest.qWait(60);QTest.mouseClick(c,Qt.MouseButton.LeftButton,pos=QPoint(x,y))
ST=ST.replace("ad:p.class","paus:v0().paused,mudo:v0().muted,skip:[...p.querySelectorAll('[class*=skip]')].filter(b=>b.offsetHeight>0).map(b=>b.className.slice(0,46)+'|'+b.innerText.slice(0,14)),ad:p.class").replace("(()=>{try{","(()=>{const v0=()=>document.querySelector('video')||{};try{",1)
for i in ids:
    if i!=ids[0]:print('salta a',js("(()=>{const a=[...document.querySelectorAll('ytd-watch-next-secondary-results-renderer a[href*=\"/watch\"]')].filter(a=>a.offsetWidth>60);const x=a[%d];if(x){x.click();return x.href.slice(-30)}return null})()"%ids.index(i)));QTest.qWait(1500)
    for _ in range(12):
        s=str(js(ST))
        if s[:1]=='{':break
        QTest.qWait(500)
    print('antes',s[:200]);'"paus":true' in s and click(400,280)
    last=None;t0=time.time()
    while time.time()-t0<(40 if len(ids)==1 else 13):
        QTest.qWait(350);s=js(ST);w.grab()
        try:d=json.loads(s)
        except Exception:print(s);continue
        key=(str(d.get('skip')),d.get('mudo'),d['st'],d['paus'],d['ad'],d.get('err'),d['v'] and (d['v'][1],d['v'][2],d['v'][3]))
        if key!=last:print(round(time.time()-T0,1),s,flush=True)
        last=key
    print('acaba',s)
w.grab().save('/tmp/fotos/yt.png')
for l in [l for l in log if 'preload' not in l][-8:]:print('  ',l)
sys.stdout.flush();os._exit(0)

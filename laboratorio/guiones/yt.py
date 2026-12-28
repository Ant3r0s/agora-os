import sys,os,time,json
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
import faulthandler;faulthandler.enable()
import navegador as N
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,qVersion
from PyQt6.QtWidgets import QApplication
from PyQt6.QtWebEngineCore import qWebEngineChromiumVersion,qWebEngineVersion
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app=QApplication(['n']);app.setQuitOnLastWindowClosed(False);N.vitral.install(app)
log=[]
old=N.Pagina.javaScriptConsoleMessage
N.Pagina.javaScriptConsoleMessage=lambda s,l,m,n,src:log.append((str(l)[-9:],m[:160],src[-50:]))
sh=N.Programa(app);sh.shield.on=os.environ.get('P')!='sin'
ask=N.Escudo.interceptRequest;cut=[]
def spy(self,info):
    ask(self,info)
    h=info.requestUrl().host()
    if N.motor.blocked(h,info.firstPartyUrl().host()):cut.append(h)
N.Escudo.interceptRequest=spy
print(qVersion(),qWebEngineVersion(),qWebEngineChromiumVersion(),'escudo',sh.shield.on);print(sh.profile.httpUserAgent())
w=sh.open(['https://www.youtube.com/watch?v=aqz-KE-bpKQ']);w.resize(1200,720)
def js(code):
    out=[];w.tab.view.page().runJavaScript(code,1,out.append);t=time.time()
    while not out and time.time()-t<4:QTest.qWait(40)
    return out[0] if out else None
QTest.qWait(6000);print(js('''JSON.stringify({h:location.host,t:document.title,ua:navigator.userAgentData&&navigator.userAgentData.brands,h264:MediaSource.isTypeSupported('video/mp4; codecs="avc1.640028"'),vp9:MediaSource.isTypeSupported('video/webm; codecs="vp9"'),av1:MediaSource.isTypeSupported('video/mp4; codecs="av01.0.08M.08"'),aac:MediaSource.isTypeSupported('audio/mp4; codecs="mp4a.40.2"'),opus:MediaSource.isTypeSupported('audio/webm; codecs="opus"')})'''))
def reject():return js('''(()=>{const b=[...document.querySelectorAll('button')].find(b=>/rechazar todo|reject all/i.test(b.innerText+' '+b.ariaLabel));if(b){b.click();return b.innerText}return null})()''')
r=reject();print('rechaza cookies',r);QTest.qWait(5000 if r else 500);r=reject();print(r)
from PyQt6.QtCore import QPoint
def click(x,y):
    v=w.tab.view;c=v.focusProxy() or v
    QTest.mouseMove(c,QPoint(x,y));QTest.qWait(60);QTest.mouseClick(c,Qt.MouseButton.LeftButton,pos=QPoint(x,y))
ST='''JSON.stringify({u:location.href.slice(-20),err:(document.querySelector('.ytp-error')||{}).innerText,ad:!!document.querySelector('.ad-showing'),v:[...document.querySelectorAll('video')].map(v=>[Math.round(v.currentTime*10)/10,v.readyState,v.paused,v.error&&v.error.message,v.videoWidth]),q:document.querySelector('.html5-video-player')?.getVideoStats?.()?.fmt})'''
click(470,300)
for k in range(3):QTest.qWait(3000);w.grab();print(js(ST),flush=True)
w.grab().save('/tmp/fotos/yt.png')
w.b_float.isVisible() and print('botón flotar')
print('otro',js("(()=>{const a=[...document.querySelectorAll('a[href*=\"/watch\"]')].filter(a=>!a.href.includes('aqz-KE')&&a.offsetWidth>60);if(a[1]){a[1].click();return a[1].href}return null})()"))
for k in range(4):QTest.qWait(3000);w.grab();print(js(ST),flush=True)
w.grab().save('/tmp/fotos/yt2.png');print('cortados',sorted(set(cut)))
for l in [l for l in log if 'preload' not in l[1]][-10:]:print(l)
sys.stdout.flush();os._exit(0)

# La vista previa maltratada: ¿aguanta KWin?
import subprocess,os,time,sys,random
from pathlib import Path
sys.path[:0]=[str(Path.home()/'.local/share/taller'),str(Path.home()/'.local/share/nimbo-centro')]
os.environ['P']='nada'
src=open('/tmp/caja/kw1.py').read().split("if P in('qml'")[0];exec(src)
from bridge import run
v.install();QTest.qWait(1200)
def kids(n):
    out=[]
    for k in range(n):w=QLabel('V%d'%k);w.resize(300+40*k,200+30*k);w.setWindowTitle('V%d'%k);w.show();out.append(w)
    QTest.qWait(300);return out
def rss():return int(subprocess.run("ps -o rss= -C kwin_wayland",shell=True,capture_output=True,text=True).stdout.split()[0])//1024
t=time.time();n=0;m0=rss();print('memoria',m0,flush=True)
while time.time()-t<26:
    ws=kids(4);ids=run("return workspace.windowList().filter(w=>String(w.caption)[0]==='V').map(w=>String(w.internalId));")
    for _ in range(12):
        v.say({'clase':'vista','x':random.randint(0,1366),'y':700,'caja':[0,0,1366,768],'color':'#4f9cf5','lado':random.choice((230,120,60)),'filas':[{'id':i,'titulo':'V','baja':random.random()<.5} for i in random.sample(ids+['{no-existe}'],random.randint(1,len(ids)))],'z':n});n+=1
        QTest.qWait(random.choice((5,30,90)))
        r=random.random()
        if r<.3 and ws:ws.pop().close()
        elif r<.5 and ws:ws[0].showMinimized()
        elif r<.7:v.say({'clase':'rotulo','x':random.randint(0,1366),'y':60,'caja':[0,0,1366,768],'texto':'Hola '*random.randint(1,30),'z':n})
        elif r<.8:v.hide()
    for w in ws:w.close()
    if not alive():print('KWIN CAE tras',n);os._exit(1)
print('vistas',n,'viva',alive(),'memoria',m0,'->',rss(),flush=True)
v.install();QTest.qWait(800);print('recolocada, pregunta',v.asking is not None,alive(),flush=True)
v.say({'clase':'vista','x':600,'y':700,'caja':[0,0,1366,768],'color':'#4f9cf5','lado':230,'filas':[{'id':'{no}','titulo':'V','baja':False}]});QTest.qWait(300)
bus.unregisterService('org.nimbo.Centro');bus.unregisterObject('/Centro');v.asking and v.reply('');QTest.qWait(900)
print('sin Ágora: vistas a la vista',run("return workspace.windowList().filter(w=>String(w.caption).startsWith('nimbo-')).length;"),alive(),flush=True);os._exit(0)

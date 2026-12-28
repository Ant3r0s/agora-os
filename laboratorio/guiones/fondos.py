import base,os,subprocess,sys,time
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QPointF
sys.path.insert(0,'/tmp/caja');import foto,threading
import vitral_ciudad as C
def bg(fn):
    out=[];t=threading.Thread(target=lambda:out.append(fn()));t.start()
    while t.is_alive():QTest.qWait(20)
    return out[0] if out else None
def shot(h,n):
    for w in h.windows:bg(lambda:foto.shot(f'{n}-{w.output_name[-1]}',w.output_name))
def st(h,n):print(n,[(w.output_name,w.role,w.city_mode,w.glass.scene,w.pages['workspace'].port.life.scene,'vive',w.pages['workspace'].port.beat.isActive(),'motor',w.glass.engine.isActive()) for w in h.windows],flush=True)
def inicio(h):
    for w in h.windows:w.page('workspace')
    QTest.qWait(2500);st(h,'inicio');shot(h,'1-fondo')
    w=h.windows[0];print('tocar el fondo',w.glass.agent_at(QPointF(683,350)));f=w.glass.frames;QTest.qWait(3000);print('repintados en 3 s con el fondo quieto',w.glass.frames-f,flush=True);return 100
def abre(h):
    for w in h.windows:
        it=next(i for i in w.dock.items if i and i[0]=='ciudad');t=time.time();it[4]();print('abrir',w.output_name,round((time.time()-t)*1000),'ms',flush=True);QTest.qWait(500)
    QTest.qWait(1500);st(h,'abierta');shot(h,'2-ciudad')
    w=h.windows[0];a=C.BY_ID['web'];p=w.glass.to_screen(QPointF(C.site(w.glass.scene,'web')['x'],C.site(w.glass.scene,'web')['y']-20));print('edificio bajo el ratón',(w.glass.agent_at(p) or {}).get('id'),flush=True);return 100
def cierra(h):
    w=h.windows[0];QTest.keyClick(w,Qt.Key.Key_Escape);QTest.qWait(700);st(h,'Esc en la primera')
    w.set_city(True);QTest.qWait(400);w.page('taller');QTest.qWait(700);st(h,'ciudad y luego Taller');w.page('workspace')
    w.open_compa('cables');QTest.qWait(900);st(h,'cables abre la ciudad');w.close_compa('cables');w.set_city(False)
    if hasattr(w,'travel'):w.travel();QTest.qWait(1200);st(h,'viaje');w.travel();QTest.qWait(700);st(h,'fin del viaje')
    for x in h.windows:x.set_city(False)
    p=subprocess.Popen(['foot','-T','prueba','sleep','30']) if __import__('shutil').which('foot') else subprocess.Popen(['python3','-c',"from PyQt6.QtWidgets import *;a=QApplication(['x']);a.setDesktopFileName('org.prueba.Uno');w=QLabel('hola');w.setWindowTitle('Uno');w.resize(400,300);w.show();a.exec()"])
    h.windows[0].set_city(True);QTest.qWait(3000);st(h,'se abre un programa con la ciudad puesta');shot(h,'3-programa')
    h.set_hour('tarde');QTest.qWait(2500);shot(h,'4-tarde');p.kill();QTest.qWait(1500);shot(h,'5-tarde-fondo');return 100
def solo(h):
    if len(h.windows)<2:return 100
    r=bg(lambda:subprocess.run(['kscreen-doctor','output.Virtual-1.disable'],capture_output=True,text=True));print('quitar pantalla',r.returncode,r.stderr[-200:]);QTest.qWait(4500);st(h,'sin la segunda');shot(h,'6-solo')
    bg(lambda:subprocess.run(['kscreen-doctor','output.Virtual-1.enable'],capture_output=True,text=True));QTest.qWait(4500);st(h,'vuelve la segunda');return 100
base.go([('',inicio),('',abre),('',cierra),('',solo)])

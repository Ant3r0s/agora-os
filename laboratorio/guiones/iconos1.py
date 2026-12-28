import base,os,subprocess,sys,time,threading,json
from pathlib import Path
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QPoint
from PyQt6.QtWidgets import QApplication,QMenu
sys.path.insert(0,'/tmp/caja');import foto,raton
D=Path.home()/'Escritorio'
import shutil;shutil.rmtree(D,ignore_errors=True);D.mkdir();(Path.home()/'.config/nimbo/escritorio.json').unlink(missing_ok=True)
for n in ('Facturas','Fotos de la boda','Trabajo'):(D/n).mkdir()
(D/'Lista de la compra.txt').write_text('pan');(D/'Un nombre larguísimo para ver cómo se parte en dos.pdf').write_text('x')
from PIL import Image;Image.new('RGB',(900,600),'#c06030').save(D/'atardecer.png')
import carpetas_color as CC;CC.paint([str(D/'Facturas')],'#1fbf83');CC.paint([str(D/'Trabajo')],'#ee4f9b')
R=[None]
def bg(fn):
    out=[];t=threading.Thread(target=lambda:out.append(fn()));t.start()
    while t.is_alive():QTest.qWait(10)
    return out[0] if out else None
def G(h,i=0):return h.windows[i].pages['workspace'].port.icons
def shot(h,n):
    for w in h.windows:bg(lambda:foto.shot(f'{n}-{w.output_name[-1]}',w.output_name))
def glob(h,i,p):
    m=G(h,i).mesa;q=m.mapTo(h.windows[i],p)+h.windows[i].sc.geometry().topLeft();return q.x(),q.y()
def at(h,i,name):return glob(h,i,next(x for x in G(h,i).icons.values() if x.row.name==name).geometry().center()-QPoint(0,18))
def cel(h,i,c):return glob(h,i,G(h,i).spot(c).center()-QPoint(0,18))
def st(h,t):print(t,[(w.output_name[-1],w.role,G(h,i).shown,dict(sorted((n,c) for n,c in G(h,i).cells.items())),[r.name for r in G(h,i).picked()]) for i,w in enumerate(h.windows)],flush=True)
def go(p):R[0].go(*p,lambda ms:QTest.qWait(ms))
def ini(h):
    for w in h.windows:w.page('workspace')
    QTest.qWait(2500);R[0]=bg(raton.Raton);st(h,'inicio');shot(h,'1-inicio')
    f=[w.glass.frames for w in h.windows];QTest.qWait(3000);print('repintados quieto',[w.glass.frames-x for w,x in zip(h.windows,f)],flush=True);return 50
def manos(h):
    T=lambda ms:QTest.qWait(ms)
    sl=lambda ms:time.sleep(ms/1000)
    def ir(p):bg(lambda:R[0].go(*p,sl))
    def lleva(a,b):bg(lambda:R[0].drag(a,b,sl));T(700)
    h.ir,h.lleva=ir,lleva;return 50
def raton_(h):
    T=QTest.qWait;ir,lleva=h.ir,h.lleva
    ir(at(h,0,'Facturas'));R[0].click();T(300);st(h,'clic')
    lleva(at(h,0,'Facturas'),cel(h,0,(4,2)));st(h,'mover en la misma')
    lleva(at(h,0,'Lista de la compra.txt'),at(h,0,'Trabajo'));T(600);st(h,'soltar en carpeta');print('dentro de Trabajo',os.listdir(D/'Trabajo'),flush=True)
    a=glob(h,0,G(h,0).spot((0,0)).topLeft()+QPoint(2,2));b=glob(h,0,QPoint(G(h,0).cell()[0]*2,G(h,0).room().bottom()-4));
    ir((b[0]+30,b[1]));R[0].say('d 272');T(100);ir(a);shot(h,'2-lazo');R[0].say('u 272');T(300);st(h,'lazo')
    if len(h.windows)>1:
        lleva(at(h,0,'atardecer.png'),cel(h,1,(5,3)));T(500);st(h,'los elegidos, a la otra pantalla');shot(h,'3-otra')
        lleva(at(h,1,'Trabajo'),cel(h,0,(2,1)));T(500);st(h,'vuelve Trabajo')
    return 50
def teclas(h):
    w=h.windows[0];g=G(h);T=QTest.qWait
    h.ir(at(h,0,'Facturas'));R[0].click();T(200);QTest.keyClick(g.mesa,Qt.Key.Key_F2);T(200);print('editor',g.edit is not None and g.edit.selectedText());shot(h,'4-nombre')
    QTest.keyClicks(g.edit,'Recibos');QTest.keyClick(g.edit,Qt.Key.Key_Return);T(900);st(h,'nombre');print('color tras renombrar',CC.color_of(D/'Recibos'))
    os.rename(D/'Recibos',D/'Papeles');T(900);st(h,'renombrada fuera')
    g.pick([str(D/'Papeles')]);QTest.keyClick(g.mesa,Qt.Key.Key_Delete);T(900);st(h,'papelera');QTest.keyClick(g.mesa,Qt.Key.Key_Z,Qt.KeyboardModifier.ControlModifier);T(900);st(h,'deshacer');print('color tras papelera',CC.color_of(D/'Papeles'))
    g.click=g.spot((5,1)).center();g.make(__import__('archivos_motor').new_folder);T(1200);st(h,'carpeta nueva');print('escribiendo',g.edit is not None);QTest.keyClick(g.mesa.window(),Qt.Key.Key_Escape);g.stop_edit()
    g.pick([str(D/'Papeles')]);QTest.keyClick(g.mesa,Qt.Key.Key_C,Qt.KeyboardModifier.ControlModifier);g.click=g.spot((6,0)).center();QTest.keyClick(g.mesa,Qt.Key.Key_V,Qt.KeyboardModifier.ControlModifier);T(1200);st(h,'copiar y pegar');print('copia con color',[(n,CC.color_of(D/n)) for n in os.listdir(D)],flush=True)
    return 50
def menus(h):
    from PyQt6.QtCore import QTimer
    T=QTest.qWait
    def icono():
        m=QApplication.activePopupWidget();print('menú icono',[a.text() for a in m.actions()] if m else None,flush=True)
        shot(h,'5-menu')
        if m:
            s=next(a.menu() for a in m.actions() if a.text()=='Color');s.popup(m.mapToGlobal(QPoint(m.width(),20)));T(400);shot(h,'6-colores');next(a for a in s.actions() if a.text().startswith('Violeta')).trigger();s.close();m.close()
    def fondo():
        m=QApplication.activePopupWidget();print('menú fondo',[a.text() for a in m.actions()] if m else None,flush=True)
        if m:
            s=next(a.menu() for a in m.actions() if a.text()=='Iconos del escritorio');s.popup(m.mapToGlobal(QPoint(m.width(),20)));T(300);shot(h,'7-fondo');s.close();m.close()
    G(h).pick([]);h.ir(at(h,0,'Trabajo'));QTimer.singleShot(900,icono);R[0].click(True);T(1800);print('color elegido',CC.color_of(D/'Trabajo'),flush=True)
    h.ir(cel(h,0,(6,3)));QTimer.singleShot(900,fondo);R[0].click(True);T(1800)
    return 50
def tam(h):
    T=QTest.qWait
    for k in ('grande','pequeno'):G(h).shelf.set('tamano',k);T(500);shot(h,'8-'+k);st(h,k)
    h.set_hour('dia');G(h).shelf.set('tamano','normal');T(1800);shot(h,'9-dia');return 50

def wins():
    from bridge import run
    return bg(lambda:run("return workspace.windowList().filter(w=>String(w.desktopFileName).includes('Archivos')).map(w=>[String(w.caption),[w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height],w.output.name]);"))
def doble(p,h):
    h.ir(p);bg(lambda:(R[0].click(),time.sleep(.05),R[0].click()))
def une(h):
    os.environ['WAYLAND_DEBUG']='client' if os.environ.get('Q')=='w' else '0'
    import escritorio_iconos as E
    o=E.Rejilla.open;E.Rejilla.open=lambda s,r:(print('ABRIR',[x.name for x in r],flush=True),o(s,r))[1]
    d=E.Icono.mousePressEvent;E.Icono.mousePressEvent=lambda s,e:(print('pulsar',s.row.name,flush=True),d(s,e))[1]
    for w in h.windows:
        t0=w.toast;w.toast=lambda a,b,t0=t0:(print('AVISO',a,b,flush=True),t0(a,b))[1]
    T=QTest.qWait;(D/'Trabajo'/'informe.pdf').write_text('x');G(h,0).send([r for r in G(h,0).shelf.rows if r.name in('Trabajo',)]);T(500);st(h,'Trabajo a la otra')
    import espacio_vista as V
    e=V.Mesa.mousePressEvent;V.Mesa.mousePressEvent=lambda s,ev:(print('mesa',s.screen.output_name,ev.position(),flush=True),e(s,ev))[1]
    p=at(h,1,'Trabajo');h.ir(p);T(300);print('quiero',p,'estoy',bg(R[0].at),'debajo',[(i.underMouse(),i.row.name) for i in G(h,1).icons.values()],flush=True);R[0].click();T(400);print('elegido',[r.name for r in G(h,1).picked()],flush=True)
    doble(at(h,1,'Trabajo'),h);t=time.time()
    while time.time()-t<6 and not wins():T(200)
    T(1500);w=wins();print('archivos',w,flush=True);st(h,'con Archivos abierto');shot(h,'a1-abierto')
    if not w:print('lanzador',open(os.environ['XDG_RUNTIME_DIR']+'/nimbo-lanzador.log').read()[-600:] if os.path.exists(os.environ['XDG_RUNTIME_DIR']+'/nimbo-lanzador.log') else 'sin registro',list(h.native.clients.values()),flush=True);return 50
    class Q(E.QDrag):
        def exec(s,*a):r=super().exec(*a);print('arrastre',r,'destino',s.target(),flush=True);return r
    E.QDrag=Q
    x,y,ww,hh=w[0][1];h.lleva(at(h,0,'atardecer.png'),(x+ww*.6,y+hh*.7));T(900);print('ratón',bg(R[0].at),'registro\n'+'\n'.join(l[:170] for l in open(os.environ['XDG_RUNTIME_DIR']+'/nimbo-lanzador.log',errors='replace') if 'data_' in l and '.motion' not in l and 'accept(' not in l or 'Error' in l or 'File' in l)[-6000:]);print('dentro de Trabajo',sorted(os.listdir(D/'Trabajo')),flush=True);st(h,'arrastrado a Archivos');shot(h,'a2-dentro')
    h.lleva((x+290,y+100),cel(h,0,(5,2)));T(900);print('dentro de Trabajo',sorted(os.listdir(D/'Trabajo')),flush=True);st(h,'sacado de Archivos');shot(h,'a3-fuera')
    return 50
def color(h):
    T=QTest.qWait;subprocess.Popen(['python3',str(Path.home()/'.local/share/nimbo-centro/archivos.py'),str(D)]);T(3500);print(wins());CC.paint([str(D/'Facturas')],'#f5b21d');T(900)
    print('en el escritorio',[(r.name,r.color) for r in G(h).shelf.rows if r.folder],flush=True);shot(h,'b1-ambos')
    w=wins()
    if w:
        x,y,ww,hh=w[0][1];h.ir((x+int(os.environ.get('Q') or 330),y+190));R[0].click(True);T(700);shot(h,'b2-menu')
    return 50
def solo(h):
    T=QTest.qWait;G(h,0).send([r for r in G(h,0).shelf.rows if r.folder]);T(500);st(h,'carpetas en la otra')
    bg(lambda:subprocess.run(['kscreen-doctor','output.Virtual-1.disable'],capture_output=True));T(4500);st(h,'sin HDMI');shot(h,'c1-solo');f=h.windows[0].glass.frames;T(2000);print('repintados',h.windows[0].glass.frames-f)
    bg(lambda:subprocess.run(['kscreen-doctor','output.Virtual-1.enable'],capture_output=True));T(4500);st(h,'vuelve HDMI');h.windows[0].set_city(True);T(900);st(h,'ciudad abierta');h.windows[0].set_city(False);T(600);st(h,'ciudad cerrada');return 50
def otra(h):
    """Con Archivos ya abierto: lo que se abre desde el escritorio y desde el Navegador tiene que salir."""
    T=QTest.qWait;n='- Sin título - Completo';(D/n).mkdir();T(700)
    subprocess.Popen(['python3',str(Path.home()/'.local/share/nimbo-centro/archivos.py'),str(Path.home())]);T(3000);print('antes',wins(),flush=True)
    if len(h.windows)>1:G(h,0).send([r for r in G(h,0).shelf.rows if r.name in (n,'Trabajo')]);T(500)
    doble(at(h,1,n),h);T(3500);print('doble clic',wins(),flush=True);shot(h,'d1')
    import navegador;fn=[getattr(navegador,k) for k in dir(navegador) if k=='show_in_folder' or k=='in_folder']
    import inspect,re;src=inspect.getsource(navegador);name=re.findall(r'def (\w+)\([^)]*\):(?:(?!\ndef ).)*ShowItems',src,re.S)[-1];print('navegador',name);getattr(navegador,name)(D/'Facturas');T(2500);print('desde el navegador',wins(),flush=True)
    return 50
P=os.environ.get('P','')
base.go([('',ini),('',manos)]+{'a':[('',raton_)],'b':[('',teclas)],'c':[('',menus),('',tam)],'d':[('',une)],'e':[('',color)],'f':[('',solo)],'g':[('',otra)]}[P],200)

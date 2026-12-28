from base import *
sys.path.insert(0,'/tmp/caja')
from PyQt6.QtWidgets import QMessageBox,QInputDialog,QApplication
import inline_dialogs as il
def later(n,ms=700):
    def f():
        w=QApplication.topLevelWidgets();h=H[0].windows[0];h.grab().save(f'/tmp/fotos/{n}.png')
        for l in list(il._layers):l.dialog.reject()
        for x in w:
            if x.isVisible() and isinstance(x,il.QDialog):x.reject()
    QTimer.singleShot(ms,f)
H=[]
def all_(h):
    H.append(h);w=h.windows[0]
    def t(n,fn):
        try:later(n);fn();QTest.qWait(850)
        except Exception as e:print('MAL',n,repr(e)[:300],flush=True)
    w.page('extras');QTest.qWait(400);x=w.pages['extras']
    t('explica',lambda:x.explain('Falta un lector de texto','La memoria visual necesita Tesseract, que lee el texto en tu PC. Instálalo en la Terminal y vuelve a encenderla:','sudo pacman -S tesseract'))
    t('memoria',x.settings)
    t('pregunta',lambda:QMessageBox.question(w,'Borrar','¿Borrar toda la memoria visual? No se puede recuperar.'))
    t('texto',lambda:QInputDialog.getText(w,'Nombre','Cómo se llama'))
    h.state['preguntas']=[{'id':'x','slot':'otro','conv':'c','text':'Ágora quiere cambiar un archivo','detail':'- antes\n+ después','options':[('si','Permitir esta vez'),('no','No')]}]
    t('permiso',lambda:h.open_ask(w))
    import paginas,json
    P=paginas.HERE;print('AQUI',P,flush=True)
    now=__import__('time').time()
    json.dump([{'name':'Firma','text':'Un saludo'},{'name':'Dirección','text':'Calle de prueba, 1'}],open(P/'snippets.json','w'))
    json.dump({'Mañanas':['org.kde.dolphin','firefox'],'Dibujar':['org.nimbo.Pizarra']},open(P/'escenas.json','w'))
    for k in ('boveda','escenas','clima'):
        w.page(k);QTest.qWait(400);w.grab().save(f'/tmp/fotos/p-{k}.png')
    w.page('clima');hs=w.findChildren(paginas.Horas)
    if hs:hs[0].show();hs[0].put([{'t':now+3600*i,'temp':6+i*1.6 if i<7 else 24-i,'pop':(i*13)%80} for i in range(12)])
    QTest.qWait(300);w.grab().save('/tmp/fotos/p-clima.png')
    w.page('building') if 0 else w.enter_building('system');QTest.qWait(700);w.grab().save('/tmp/fotos/p-edificio.png')
    for k in ('legacy',):
        w.page(k);v=w.pages[k]
        for tab in ('investigacion','simulacro','radar','auditar','panel','campo'):
            try:v.show_tab(tab);QTest.qWait(1500 if tab=='investigacion' else 500);w.grab().save(f'/tmp/fotos/f-{tab}.png')
            except Exception as e:print('MAL',tab,repr(e)[:200],flush=True)
    w.page('home') if 'home' in w.pages else None
    return 10
go([('',all_)])

import sys
src=open('/tmp/caja/correo1.py').read();i=src.index("a=sh.accounts[0];k=next(");src=src[:i].replace("alta('mala');print('clave mala',wait(lambda:'no acepta' in W.said.text()));","")
exec(src)
from PyQt6.QtWidgets import QMenu
C.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:('',''));C.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''))
C.ask_time=lambda *a:None
C.ask=lambda *a,**k:('si',{'nombre':'Eva','alias':'Casa','firma':'Un saludo','clave':'buena'}) if len(a)>3 and a[3] else 'no'
got=[];real=C.fill
C.under=lambda b,rows:got.append(rows)
def leaves(rows,pre=''):
    for r in rows:
        if r and isinstance(r[1],list):yield from leaves(r[1],pre+r[0]+'>')
        elif r and r[1]:yield pre+r[0],r[1]
import piezas_vida,lazos;piezas_vida.pick_one=lambda *a,**k:None;lazos._run=lambda a:None
R=w.reader;n=0
def choose(word):
    w.find.setText('');w.refresh();k=next(k for k,r in enumerate(w.model.items) if word in r['asunto']);w.list.setCurrentIndex(w.model.index(-1) if 0 else w.model.index(k));R.show_talk(w.place[0],w.model.items[k]);return wait(lambda:R.msg and R.now and R.now['uid']==R.now['uid'] and word in R.title.text() and w.busy<1)
def click(make,word):
    global n
    choose(word);got.clear();make();names=[x for x,_ in leaves(got[0])]
    for name in names:
        try:
            if not any(word in r['asunto'] for r in w.model.items):F.seed();w.sync();wait(lambda:w.busy<1 and any(word in r['asunto'] for r in w.model.items))
            choose(word);got.clear();make();fn=dict(leaves(got[0])).get(name)
            if fn is None:print('ya no está',name);continue
            fn();QTest.qWait(150);wait(lambda:w.busy<1,6);n+=1;print('  ok',name,'|',w.said.text()[:60],w.aviso.text.text()[:60] if w.aviso.isVisible() else '',flush=True)
        except Exception:oops(*sys.exc_info())
        for e in [x for x in sh.windows if isinstance(x,C.Escribir)]:e.sent=True;e.close()
click(R.more,'Novedades')
choose('caldera');R.show_one(R.talk[0]);wait(lambda:R.files)
def files():R.show_one(R.talk[0]);wait(lambda:R.files);R.file_menu(R.files[0][0])
click(files,'caldera');R.open_file(R.files[1][0]);print('programa:',w.aviso.text.text());R.forward();e=sh.windows[-1];print('reenvía',e.files and [Path(f).name for f in e.files]);e.sent=True;e.close();R.reply(True);e=sh.windows[-1];print('firma','Un saludo' in e.text.toPlainText(),e.lines['para'].text());e.drop();e.sent=True;e.close()
click(w.settings,'caldera');print('avanza')
print('entradas',n,'errores',len(bad),flush=True);os._exit(0)

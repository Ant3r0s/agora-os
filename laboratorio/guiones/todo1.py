from base import *
sys.path.insert(0,'/tmp/caja');import foto
Q=os.environ.get('Q','a')
SETS={'a':['chat','agents','system','settings_catalogue','apps','palette','advanced','advanced/telegram','cola','routines','calendar','mine/tareas','mine/notas','boveda','historial','escenas','media','ambiente','clima','timeline','perfiles','opnotes','redlog','settings','models','overview','windows','notifications','guide','dashboard','descubre','building'],
 'b':['taller/'+k for k in 'duelo actas museo seguir gastos vigia descargas lento copiado tiempo proyectos foco horas convertir pesos'.split()]+['extras'],'c':[]}
def snap(w,n):
    w.grab().scaledToWidth(760,Qt.TransformationMode.SmoothTransformation).save(f'/tmp/fotos/{n}.png')
def all_(h):
    w=h.windows[0];rows=list(SETS[Q])
    if Q=='c':
        for page in ('juegos','legacy','extras'):
            try:w.page(page);QTest.qWait(300)
            except Exception as e:print('MAL',page,repr(e)[:200]);continue
            v=w.pages.get(page);keys=[k for k in getattr(v,'tabs',{})] or list(getattr(v,'keys',[])) ;print(page,type(v).__name__,keys,flush=True)
            for k in keys or ['']:
                try:
                    (v.show_tab(k) if hasattr(v,'show_tab') and k else None);QTest.qWait(450);snap(w,f'{page}-{k}')
                except Exception as e:print('MAL',page,k,repr(e)[:200],flush=True)
        return 10
    for r in rows:
        page,_,tab=r.partition('/')
        try:
            if page=='building':w.enter_building('system')
            else:w.page(page)
            v=w.pages.get(page)
            if tab:v.show_tab(tab)
            if v is None:print('sin página',r,flush=True);continue
            QTest.qWait(500);snap(w,r.replace('/','-'))
        except Exception as e:print('MAL',r,repr(e)[:200],flush=True)
    return 10
go([('',all_)])

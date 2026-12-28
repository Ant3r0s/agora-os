from base import *
import tono
F={'fuego':[{'c':'#f07d1d','p':1.0}],'varios':[{'c':'#1b59e0','p':.4},{'c':'#e01b6a','p':.35},{'c':'#f5b21d','p':.25}]}
def put(n,on=True):tono.write({'titulo':'x','autor':'y','suena':on,'colores':F[n]} if n else {})
def look(n):
    def f(h):put(n);return 2600
    return f
def hora(h):centro.vitral.choose(os.environ.get('HORA') or 'dia');h.retone();return 900
def eng(h):g=h.windows[0].glass;print('  motor',g.engine.isActive(),g.engine.interval(),'brillo',round(g.glow,2),'fase',round(g.phase,2),flush=True)
def pausa(h):put('fuego',False);QTest.qWait(3000);eng(h)
def nada(h):put('');QTest.qWait(4500);eng(h)
def page(h):h.windows[0].page('control');return 1500
def off(h):
    import vitral_tono;put('fuego');QTest.qWait(1500);vitral_tono.choose(False);QTest.qWait(3000);eng(h);vitral_tono.choose(True);QTest.qWait(2500);eng(h)
go([('',hora),('fuego',look('fuego')),('',eng),('varios',look('varios')),('hoy',page),('',pausa),('',nada),('normal',lambda h:200),('',off)],200)

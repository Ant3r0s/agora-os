from base import *
import subprocess
sys.path.insert(0,'/tmp/caja');import foto
import shutil;shutil.rmtree(Path.home()/'.local/state/nimbo/actualizar',ignore_errors=True)
fb=Path('/tmp/fb');fb.mkdir()
(fb/'checkupdates').write_text('#!/bin/bash\nsleep .5\n[ -e /tmp/malo ] && exit 1\nprintf "linux-cachyos 7.4.0-2 -> 7.4.1-1\\nmesa 1:26.3-1 -> 1:26.3.1-1\\nfirefox 146.0-1 -> 146.0.1-1\\ngimp 3.0-1 -> 3.2-1\\n"\n')
(fb/'sudo').write_text('''#!/bin/bash
read -rsp "[sudo] contraseña para ana: " x; echo
echo ":: Sincronizando las bases de datos de los paquetes..."; echo " core está actualizado"
echo ":: Iniciando actualización completa del sistema..."; echo; echo "Paquetes (4) firefox-146.0.1-1 gimp-3.2-1 linux-cachyos-7.4.1-1 mesa-1:26.3.1-1"; echo
read -rp ":: ¿Continuar con la instalación? [S/n] " y; [ "$y" = n ] && exit 1
for i in 1 2 3 4; do printf "(%d/4) actualizando cosa-$i   [----------------] 100%%\\n" $i; sleep .8; done
touch /tmp/hecho; exit 0
''')
for f in fb.iterdir():f.chmod(0o755)
os.environ['PATH']=f'{fb}:'+os.environ['PATH']
import actualizar_vista as V, nimbo_actualizar as M
V.Obra.launch=staticmethod(lambda argv:subprocess.Popen(argv))
M.news=lambda *a,**k:[]
base_v={'linux-cachyos':'1','mesa':'1','snap-pac':'1','firefox':'1','a':'1'}
M.versions=lambda:{k:('2' if Path('/tmp/hecho').exists() and k!='a' and k!='snap-pac' else v) for k,v in base_v.items()}
M.failing=lambda:[]
def snap(n):
    for w in N[0].windows:
        try:foto.shot(n+'-'+w.output_name,w.output_name)
        except Exception as e:print('foto',repr(e)[:160],flush=True)
N=[None]
def st(t):
    o=N[0].obra;print(t,o.state,o.words(),o.want,o.step,[[k[0] for k in c.keys] for c in o.cards()],[c.size().width() for c in o.cards()],[c.size().height() for c in o.cards()],flush=True)
def until(states,t=9000):
    for _ in range(t//50):
        if N[0].obra.state in states:return
        QTest.qWait(50)
def a(h):N[0]=h;[w.page('control') for w in h.windows];QTest.qWait(1200);until(['hay']);QTest.qWait(300);st('novedades');snap('0-hay');return 50
def b(h):h.obra.start();until(['marcha']);QTest.qWait(500);st('clave');snap('1-clave');h.windows[0].update_card.console.setFocus();QTest.keyClicks(h.windows[0].update_card.console,'secreto');QTest.keyClick(h.windows[0].update_card.console,Qt.Key.Key_Return);return 500
def c(h):st('pregunta');snap('2-pregunta');assert b'secreto' not in h.obra.said;h.windows[0].power('reboot');h.windows[0].update_card.answer(h.obra.want,True);return 1500
def d(h):st('en marcha');snap('3-marcha');h.obra.wire.abort() if False else None;until(['hecho'],12000);QTest.qWait(300);st('hecho');snap('4-hecho');return 50
def e(h):h.obra.close();QTest.qWait(300);st('luego');snap('5-luego');print('tras reiniciar Ágora',V.Obra(h).words(),flush=True);return 50
def f(h):
    w=h.windows[0];o=h.obra;o.later=False;o.done={};o.said=b'';Path('/tmp/malo').touch();o.look(True);until(['error'],20000);QTest.qWait(300);print(o.words());snap('6-error')
    o.state='hecho';o.done={'codigo':1,'cambios':3,'rotos':['bluetooth.service'],'nimbo':[],'reiniciar':False};o.said=b'error: algo\r\n';o.changed.emit();QTest.qWait(400);print([k[0] for k in w.update_card.keys]);snap('7-mal')
    o.said=b'';o.done={};Path('/tmp/malo').unlink();o.look(True);until(['hay']);h.bridge.Ir('pagina:taller/actualizar');QTest.qWait(700);snap('8-taller');return 50
go([('',x) for x in (a,b,c,d,e,f)])

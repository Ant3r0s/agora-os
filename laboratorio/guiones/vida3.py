import sys,os,time,json,subprocess
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
os.environ['NIMBO_AO']='null'
import casa,vitral,lazos,melodia_motor as M
subprocess.run(['rm','-rf',str(M.FILE.parent),str(M.CACHE)])
f=M.folder();f.mkdir(parents=True,exist_ok=True)
for n,t in((1,220),(2,330),(3,440)):subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'sine=f={t}:d={4 if n==1 else 40}','-metadata',f'title=Tono {n}','-metadata','artist=Prueba',str(f/f'{n}.mp3')])
import melodia as A
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
app=QApplication(['a']);app.setDesktopFileName(A.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
lazos._run=lambda a:print('LANZA',[str(x)[-90:] for x in a[1:]],flush=True)
def pic(w,n):QTest.qWait(350);w.grab().save(f'/tmp/fotos/{n}.png')
def ctl(*a):
    p=subprocess.Popen(['playerctl','-p','agora_musica',*a],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    while p.poll() is None:QTest.qWait(30)
    return p.stdout.read().strip()
net=os.environ.get('P')=='red'
if not net:M.search=lambda s,w,n=20:[x for x in M.known(w,n) if x['fuente']=='mio'] if s=='mio' else [{'fuente':s,'id':f'{s}{k}','titulo':f'{w or "Emisora"} {k}','autor':'Alguien','album':'','dura':0 if s=='radio' else 200,'url':str(f/'2.mp3'),'caratula':'','pagina':'https://x.y','vivo':s=='radio'} for k in range(3)];M.lyrics=lambda s:[(0,'una'),(2,'dos'),(9,'tres')];M.similar=lambda s,n=25:M.search('youtube','pare')
sh=app.shell=A.Programa(app);w=sh.open([]);QTest.qWait(1500);w.go('mio');QTest.qWait(600);print('mías',[r['titulo'] for r in w.list.rows.items])
if net:
    w.go('todo');w.search.setText('kevin macleod');QTest.qWait(6500);print('todo',{k:len(v) if isinstance(v,list) else str(v) for k,v in w.found.items()});QTest.qWait(1500);pic(w,'busca')
    for src in('libre','archivo') if os.environ.get('Q') else ('youtube','audius','radio'):
        w.search.setText('jazz' if src in('radio','libre','archivo') else 'kevin macleod');w.go(src);QTest.qWait(3500)
        if not w.list.rows.items:print(src,'nada');continue
        w.play_row(w.list.rows.items[0]);t=time.time()
        if src=='archivo':
            while not w.album and time.time()-t<12:QTest.qWait(100)
            print('disco',w.album,len(w.list.rows.items));w.play_row(w.list.rows.items[0])
        while sh.sound.at<2 and time.time()-t<13:QTest.qWait(100)
        print(src,'suena' if sh.sound.at>=2 else 'NO',round(time.time()-t,1),sh.song['titulo'][:30],sh.live[:40],bool(sh.art))
        if src=='youtube':pic(w,'yt')
else:
    w.play_row(w.list.rows.items[0]);QTest.qWait(1500);print('suena',sh.sound.at>0,sh.sound.long,ctl('status'),ctl('metadata','title'),ctl('metadata','artist'))
    QTest.qWait(4200);print('siguiente sola',sh.song['titulo'],sh.sound.at)
    print(ctl('pause') or 'ok');QTest.qWait(300);a=sh.sound.at;QTest.qWait(700);print('pausa',ctl('status'),sh.sound.at==a);ctl('play');ctl('position','20');QTest.qWait(500);print('salta',19<sh.sound.at<23,ctl('position')[:2])
    ctl('next');QTest.qWait(500);print('playerctl next',sh.song['titulo']);w.tab(1);QTest.qWait(2600);print('letra',w.words.currentRow(),w.words.count())
    print('gesto',sh.door.Gesto('corazon'),sh.liked,sh.door.Gesto('palma'),sh.sound.paused,sh.door.Gesto('palma'))
    sh.next();QTest.qWait(700);print('parecidas',sh.song['titulo'],len(sh.queue));l=M.new_list('Mía',sh.queue);w.go(l);print('lista',len(w.list.rows.items));w.go('gusta');print('gusta',len(w.list.rows.items))
    sh.play([{**sh.song,'url':'/no/existe.mp3'},M.shelf('mio')[1]]);QTest.qWait(1200);print('rota',sh.song['titulo'],w.aviso.text.text())
    w.tab(0);w.go('todo');w.search.setText('Tono');QTest.qWait(1100);print('busca',len(w.list.rows.items),repr(w.fact.text()));pic(w,'musica')
    w.resize(420,600);QTest.qWait(100);pic(w,'m_e1');w.flip();pic(w,'m_e2');vitral.choose('dia');vitral.paint(app);w.resize(1120,740);w.dressed();pic(w,'m_dia')
    print('orden',sh.ordered({'pon':'Tono 3'}),sh.ordered({'accion':'pausa'}));sh.toggle(True);QTest.qWait(300)
    w.close();QTest.qWait(700);print('sin ventana',sh.stays,ctl('status'));sh.toggle(False);print('guarda',json.loads(A.STATE.read_text())['k'],len(json.loads(A.STATE.read_text())['cola']))
pid=sh.sound.proc.processId();sh.sound.stop();print('mpv fuera',not os.path.exists(f'/proc/{pid}'),'errores',len(bad),flush=True);os._exit(0)

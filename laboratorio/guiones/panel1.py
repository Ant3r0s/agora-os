"""Los gestos del panel táctil: no hay forma de fingir dedos, así que unas teclas llaman a lo mismo que llama KWin."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    A=Path.home()/'.local/share/nimbo-centro'
    q=(A/'gestos.qml').read_text();keys=[("F1","root.pull('arriba',.04);root.held=true"),("F2","root.pull('arriba',.5)"),("F3","root.pull('arriba',1);root.done('arriba')"),("F4","root.pull('abajo',.6)"),("F5","root.done('abajo')"),("F6","root.pull('derecha',.6)"),("F7","root.pull('derecha',1);root.done('derecha')"),("F8","root.drop('arriba')")]
    q=q.replace("    readonly property QtObject g1:",''.join(f"    readonly property QtObject k{n}: ShortcutHandler {{ name: 'prueba{n}'; text: 'prueba{n}'; sequence: '{k}'; onActivated: {{ {c} }} }}\n" for n,(k,c) in enumerate(keys))+"    readonly property QtObject g1:",1)
    f=Path('/tmp/prueba.qml');f.write_text(q)
    import workspace;workspace.unregister('nimbo-gestos-panel');workspace.register('nimbo-gestos-panel',f,declarative=True)
    r=subprocess.run([str(A.parent/'taller/register-kwin-script'),'nimbo-espacios',str(A/'espacios.js')],capture_output=True,text=True)
    w=h.windows[0];w.page('workspace');T(600);v=w.pages['workspace'];R=Raton();ps=[]
    for i,n in enumerate(['Uno','Dos','Tres']):ps.append(subprocess.Popen(['python3','-c',APP.replace('%s',n)]));opened(h,i+1)
    key=next(k for k,m in h.native.clients.items() if m['title']=='Uno');h.native.minimize(key);T(700)
    shot=lambda n:bg(lambda:foto.shot(n,w.output_name))
    def f_(n,t=500):R.say(f'k {58+n}');T(40);R.say(f'l {58+n}');T(t)
    f_(1);f_(2);shot('1-medio');f_(8,600);shot('2-soltado')
    f_(1,60);f_(3,700);shot('3-mesa')
    R.go(400,300,T);T(400);shot('4-encima');f_(4);shot('5-bajando');f_(8,500);f_(5,600);shot('6-cerrada')
    f_(3,700)
    import re
    print('activa antes',(h.native.clients.get(v.current_id()) or {}).get('title'));R.go(1000,300,T);T(200);R.click();T(1300);print('activa después',(h.native.clients.get(v.current_id()) or {}).get('title'));shot('7-elegida')
    f_(6,200);shot('8-lado');f_(7,900);print('espacio',v.space)
    f_(5,1000);shot('9-despejado');f_(5,900)
    f_(3,700);[p.kill() for p in ps];T(1500);shot('10-sin-ventanas')
    import vistas;print('apagar',vistas.fingers(False),'encender',vistas.fingers(True),workspace._scripting('isScriptLoaded','nimbo-gestos-panel').stdout.strip(),subprocess.run(['kreadconfig6','--file','kwinrc','--group','Plugins','--key','slideEnabled'],capture_output=True,text=True).stdout.strip())
    T(500);q=subprocess.Popen(['python3','-c',APP.replace('%s','Nueva')]);opened(h,1);q.kill();T(900);print('tras recargar');T(100);print('kwin vivo',subprocess.run(['pgrep','-c','-x','kwin_wayland'],capture_output=True,text=True).stdout.strip())
    return 200
base.go([('',va)])

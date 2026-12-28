"""Tres pantallas virtuales: dos de siempre y la tercera hace de tableta (se enciende y se apaga con un krfb fingido)."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    os.environ['PATH']='/tmp/b:'+os.environ['PATH'];Path('/tmp/b').mkdir(exist_ok=True);import json
    ids=[o['name'] for o in json.loads(subprocess.run(['kscreen-doctor','-j'],capture_output=True,text=True).stdout)['outputs']];tab=ids[-1]
    K=lambda *a:subprocess.run(['kscreen-doctor',*a],capture_output=True)
    K(f'output.{tab}.disable');T(1500)
    K(f'output.{ids[0]}.position.1366,0',f'output.{ids[1]}.position.0,200',f'output.{ids[1]}.priority.1',f'output.{ids[0]}.priority.2');T(1500)
    Path('/tmp/b/krfb-virtualmonitor').write_text(f'#!/bin/sh\necho "$@" > /tmp/krfb.txt\nkscreen-doctor output.{tab}.enable output.{tab}.position.0,0 output.{tab}.priority.1 output.{ids[0]}.position.2732,0\ntrap "kscreen-doctor output.{tab}.disable; exit" TERM\nwhile :;do sleep .2;done\n')
    Path('/tmp/b/adb').write_text('''#!/bin/sh
echo "$*" >> /tmp/adb.log
case "$*" in devices*) printf 'List\\nTAB1 device model:Galaxy_Tab_S9 x\\n';; *"wm size") echo "Physical size: 1600x2560";; *"am start"*) [ -f /tmp/sinapp ] && echo "Error: Activity not started, unable to resolve Intent";; *wait-for-disconnect) while [ ! -f /tmp/fuera ];do sleep .2;done;; *--list) echo "UsbFfs tcp:5000 tcp:5000";; esac
''');[os.chmod('/tmp/b/'+f,0o755) for f in('krfb-virtualmonitor','adb')]
    import tercera as X,equipo_motor as E
    on=[0]
    def launch(a):on[0]=subprocess.Popen(a)
    def halt():
        if on[0]:subprocess.run(['pkill','-TERM','-f','b/krfb-virtual']);on[0].wait(8);on[0]=0
    X.launch,X.halt,X.alive=launch,halt,lambda:bool(on[0]) and on[0].poll() is None
    P=lambda:sorted((r['id'][-1],r['x'],r['y'],r['w'],r['principal']) for r in E.places());print('antes',P())
    r=[];bg(lambda:r.append(X.start('TAB1')));T(3000);print('puesta',r,P(),'ventanas de Ágora',len(h.windows));print(Path('/tmp/krfb.txt').read_text().split('--password')[0],X.state())
    foto.shot('tableta',tab) if False else bg(lambda:foto.shot('tableta',tab))
    bg(X.stop);T(1800);print('quitada',P(),len(h.windows));Path('/tmp/sinapp').touch()
    def bad():
        try:X.start('TAB1')
        except ValueError as e:print(type(e).__name__,e)
    bg(bad);T(1500);print('sin visor',P());X.launch=launch;Path('/tmp/sinapp').unlink();bg(lambda:X.start('TAB1'));T(3000);print('otra vez',P());Path('/tmp/fuera').touch();T(4500);print('sin cable',P(),X.alive(),X.BEFORE.exists());print(X.fit('Physical size: 1080x2400\nOverride size: 720x1600'),X.fit(''));log=Path('/tmp/adb.log').read_text();import re as R;print(R.sub(r'VncPassword=\w+','VncPassword=…',log)[-500:])
    return 200
base.go([('',va)])

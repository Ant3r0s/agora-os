"""El ciclo entero con swayidle de verdad, KWin de verdad y una pantalla que al volver ignora las dos primeras órdenes."""
import base,os,subprocess,time
from pathlib import Path
from PyQt6.QtTest import QTest
T=QTest.qWait
def va(h):
    from raton import Raton
    b=Path('/tmp/b');b.mkdir();(b/'luz').write_text('30');(b/'sorda').write_text('0')
    k=b/'kscreen-doctor';k.write_text('''#!/bin/bash
cd /tmp/b
if [ "$1" = -o ]; then echo "Output: 1 eDP-1 x"; echo "	Brightness control: supported, set to 100% and dimming to $(cat luz)%"; exit; fi
n=$(cat sorda); if [ "$n" -gt 0 ]; then echo $((n-1)) > sorda; exit; fi
echo "${1##*.}" > luz
''');k.chmod(0o755);os.environ['PATH']='/tmp/b:'+os.environ['PATH']
    P=str(Path.home()/'.local/share/nimbo-centro');R=Raton();R.go(300,300,T)
    luz=lambda n:print(f'{n:34}',(b/'luz').read_text().strip(),flush=True)
    p=subprocess.Popen(['python3','-c',f"import sys;sys.path.insert(0,{P!r});import penumbra;penumbra.AFTER={{'enchufado':3,'bateria':2}};penumbra.watch()"]);T(900);luz('arranca atascada: la quita')
    T(4500);luz('nadie');(b/'sorda').write_text('2');R.go(500,400,T);T(500);luz('vuelve, pantalla sorda');T(3800);R.go(520,420,T);luz('insiste y lo consigue')
    T(5000);luz('nadie otra vez');R.go(300,300,T);T(700);luz('vuelve');T(4500);luz('nadie');p.terminate();T(900);luz('parar el servicio la devuelve')
    print((Path.home()/'.config/powerdevilrc').read_text().replace('\n',' '));return 100
base.go([('',va)])

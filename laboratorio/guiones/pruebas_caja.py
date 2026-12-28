import subprocess,glob,os
from concurrent.futures import ThreadPoolExecutor
D=os.path.expanduser('~/.local/share/taller')
def run(f):
    try:r=subprocess.run(['python3',f],cwd=D,capture_output=True,text=True,timeout=50,env={**os.environ,'QT_QPA_PLATFORM':'offscreen'});t=(r.stderr+r.stdout)
    except subprocess.TimeoutExpired:return os.path.basename(f)+' TIEMPO'
    L=[l for l in t.split('\n') if l.startswith(('Ran','OK','FAILED','FAIL:','ERROR:'))]
    return os.path.basename(f)+' rc='+str(r.returncode)+' '+' | '.join(L)+('' if r.returncode==0 else '\n   '+t[-500:].replace('\n','\n   '))
with ThreadPoolExecutor(3) as e:
    for x in e.map(run,sorted(glob.glob(D+'/pruebas/test_*.py'))):print(x,flush=True)

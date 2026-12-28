from base import *
import ctypes,gc
def pss():return {l.split(':')[0]:int(l.split()[1])//1024 for l in open('/proc/self/smaps_rollup') if l.startswith(('Pss:','Pss_Anon'))}
def a(h):
    QTest.qWait(5000);print('MEM',pss());gc.collect();print('gc',pss());ctypes.CDLL(None).malloc_trim(0);print('trim',pss())
    m=[]
    cur=None
    for l in open('/proc/self/smaps'):
        f=l.split()
        if '-' in f[0] and not f[0].endswith(':'):cur=f[5] if len(f)>5 else '[anon]'
        elif f[0]=='Pss:':m.append((int(f[1]),cur))
    d={}
    for k,c in m:d[c]=d.get(c,0)+k
    for c,k in sorted(d.items(),key=lambda r:-r[1])[:14]:print('  ',k//1024,c)
    print('módulos',len(sys.modules),[x for x in ('numpy','torch','cv2','PyQt6.QtWebEngineCore','requests','sympy','PIL','pandas') if x in sys.modules],flush=True)
    return 100
go([('',a)],100)

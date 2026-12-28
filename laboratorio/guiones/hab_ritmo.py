import sys,os,time,cProfile,pstats,resource
from pathlib import Path
os.environ['GDK_BACKEND']='wayland';H=Path.home();sys.path[:0]=[str(H/'.local/share/taller')];sys.argv=['habitantes.py']
import habitantes as HA
from gi.repository import GLib,Gtk
import inspect
src=inspect.getsource(HA);i=src.index("if __name__");
T=[c for c in vars(HA).values() if inspect.isclass(c) and hasattr(c,'tick') and hasattr(c,'look')][0]
n={'tick':0,'paint':0,'moving':0}
_t=T.tick
def tick(s,ms):n['tick']+=1;n[f'ms{ms}']=n.get(f'ms{ms}',0)+1;return _t(s,ms)
T.tick=tick;_p=HA.Skin.paint
def paint(s,*a):n['paint']+=1;return _p(s,*a)
HA.Skin.paint=paint
def mide():
    n.update({k:0 for k in n});a=resource.getrusage(0);t=time.time();pr.enable();return False
pr=cProfile.Profile();st=[0,0]
def ini():st[0]=time.process_time();st[1]=time.time();[n.__setitem__(k,0) for k in n];(pr.enable() if os.environ.get('P') else None);return False
def fin():
    pr.disable();d=time.time()-st[1];print(f'cpu {100*(time.process_time()-st[0])/d:.1f}%',{k:round(v/d,1) for k,v in n.items()},'skins',len(town[0].skins) if town else '',flush=True)
    if os.environ.get('P'):pstats.Stats(pr,stream=sys.stdout).sort_stats('tottime').print_stats(28)
    sys.stdout.flush();os._exit(0)
town=[];_i=T.__init__
def init(s,*a,**k):town.append(s);_i(s,*a,**k)
T.__init__=init
GLib.timeout_add(14000,ini);GLib.timeout_add(29000,fin)
exec(compile(src[i:].replace('if __name__ == ','if "__main__" == '),'m','exec'),HA.__dict__)

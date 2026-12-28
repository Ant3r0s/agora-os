"""¿De dónde sale la raya negra bajo la cámara? Con sombra y marco, sin pintar nada, y con la imagen quitada."""
src=open('/tmp/caja/camara2.py').read().split('\ndef va(h):')[0];exec(src)
def va(h):
    w=h.windows[0];w.page('workspace');T(900);ON.touch()
    dump="""
real=O.Ojo.paint
def paint(self,w,c):
    r=real(self,w,c);t=c.get_group_target();t.flush();c2=cairo.ImageSurface(cairo.FORMAT_ARGB32,w.get_allocated_width(),w.get_allocated_height());k=cairo.Context(c2);k.set_source_surface(t,0,0);k.set_operator(1);k.paint();d=bytes(c2.get_data());q=c2.get_stride()
    x=int(self.cam[0]+77)
    print(type(t).__name__,c.clip_extents(),w.get_allocated_height(),self.sheet,[tuple(d[y*q+x*4:y*q+x*4+4]) for y in range(c2.get_height()-5,c2.get_height())],file=sys.stderr,flush=True);return r
O.Ojo.paint=paint
"""
    for n,extra in (('dump',dump),('aire',"import re,inspect\nsrc=inspect.getsource(O.Ojo.settle).replace('else 8)) - top','else 0)) - top');import textwrap;ns=O.__dict__;exec(textwrap.dedent(src),ns);O.Ojo.settle=ns['settle']\n"),('sinsombra',"O.rounded0=O.rounded\n")):
        code=open('/tmp/caja/ojo_falso.py').read().replace('o=O.Ojo();',extra+'o=O.Ojo();');code=code+'' if n!='sinimagen' else code.replace('self.image=s;','')
        Path('/tmp/o_%s.py'%n).write_text(code);E=subprocess.Popen(['python3','-u','/tmp/o_%s.py'%n],env={**os.environ,'GDK_BACKEND':'wayland'},stderr=open('/tmp/fotos/%s.log'%n,'w'));T(3200)
        bg(lambda:foto.shot(n,w.output_name));print(n,cam()['caja'],flush=True);E.kill();T(500)
    return 100
base.go([('',va)])

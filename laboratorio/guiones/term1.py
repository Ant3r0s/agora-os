import os,sys,time,subprocess,traceback,functools;print=functools.partial(print,flush=True)
from pathlib import Path
B=Path.home()/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(B),str(Path.home()/'.local/share/taller')]
os.environ['GDK_BACKEND']='wayland';os.environ['SHELL']='/usr/bin/zsh'
c=Path.home()/'.config/Ágora';c.mkdir(parents=True,exist_ok=True);(c/'Apariencia.conf').write_text('[General]\nhora_vidrio='+(os.environ['HORA'] or 'noche')+'\n')
(Path.home()/'.zshrc').write_text('PROMPT="%F{green}➜%f  %F{cyan}%1~%f "\nHISTFILE=~/.zsh_history\nalias hola="echo hola"\nZMARCA=si\n')
(Path.home()/'Documentos').mkdir(exist_ok=True)
import terminal as T
from gi.repository import GLib,Gtk,Gdk,Vte
A=T.Programa();A.register(None)
w=A.open_window(str(Path.home()));w.resize(1100,620)
def wait(s):
    end=time.monotonic()+s
    while time.monotonic()<end:
        while Gtk.events_pending():Gtk.main_iteration()
        time.sleep(.01)
def run(t,s=.7):
    p=w.panel;e=Gdk.Event.new(Gdk.EventType.KEY_PRESS);p.vte.feed_child(t.encode());wait(.25);p.row=p.vte.get_cursor_position()[1];p.vte.feed_child(b'\r');wait(s)
def lay():
    a=w.get_allocation();w.queue_resize();w.check_resize();w.size_allocate(a);w.get_child().size_allocate(a);return a
def shot(n):
    import cairo
    lay();wait(.5);a=lay();s=cairo.ImageSurface(cairo.FORMAT_ARGB32,a.width,a.height);w.draw(cairo.Context(s));s.write_to_png(f'/tmp/fotos/{n}.png');print('foto',n)
Gtk.Settings.get_default().set_property('gtk-enable-animations',False)
try:
    wait(2);p=w.panel;print('prompt',p.at_prompt,'pid',p.pid)
    run('echo $ZDOTDIR-$ZMARCA; hola');print('zdotdir',p.output(p.marks[-1]))
    run('ls -la --color=always /usr | head -12');run('printf "\\e[31mrojo\\e[32m verde\\e[33m amarillo\\e[34m azul\\e[35m magenta\\e[36m cian\\e[0m ❯  \\n"; echo https://archlinux.org ~/Documentos')
    run('ls /no-existe');print('marcas',[(m['row'],m['que'][:30],m['code'],round(m['took'],2)) for m in p.marks]);print('salida',repr(p.output(p.marks[-1])),'barra',w.shelf.get_reveal_child());shot('1-fallo')
    print('lineas',[p.line(m['row']) for m in p.marks])
    w.shut_bar();w.split(False);wait(1);run('cd Documentos; for i in 1 2 3; do echo linea $i; done');shot('2-dividida');wait(.4);print('tras dividir',[(m['row'],p.line(m['row'])[:30]) for m in p.marks],'cwd',w.panel.cwd())
    run('sleep 30',.4);print('en marcha',w.panel.running());w.close_panel(w.panel);wait(.3);shot('3-marcha');print('sigue',len(w.panels()));w.close_panel(w.panel,True);wait(.6);print('quedan',len(w.panels()),w.panel is p)
    p.paste('echo uno\necho dos\n');wait(.4);shot('4-pegar');w.shut_bar()
    w.new_tab();wait(1);print('pestañas',w.named)
    real=subprocess.Popen
    T.subprocess.Popen=lambda a,**k:real(['python3','-c','print("```\\ndu -ah . | sort -rh | head -10\\nrm -rf /\\n```")'],**k) if 'gota_motor' in str(a) else real(a,**k)
    w.ask();wait(.3);shot('5-dilo');w.propose('los más grandes','claude');wait(1.2);print('propuesta',w.panel.line(w.panel.vte.get_cursor_position()[1]),'ejecutada',len(w.panel.marks));shot('6-propuesta')
    w.go(0);w.split(True);wait(.5);shot('8-abajo');w.close_panel(w.panel,True);w.go(1);wait(.3);w.panel.vte.feed_child(b'\x15');wait(.2);t=time.monotonic();run('seq 1 200000',2.2);m=w.panel.marks[-1];print('200000 líneas en %.2f s'%m['took'],m['code'])
    w.find();w.bar.get_children()[0].set_text('19999');w.bar.get_children()[0].activate();wait(.3);shot('7-buscar');w.shut_bar()
    w.jump(-1);w.clean();wait(.4);print('limpia',len(w.panel.marks));w.zoom(1);wait(.2)
    print([T.one_line(x) for x in ('```sh\nls\n```','`df -h`','# nota\nls -l','ls\x1b[A\rrm')])
    import resource;print('MB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1000)
    t=time.process_time();wait(4);print('CPU en reposo %.3f s en 4'%(time.process_time()-t))
except Exception:traceback.print_exc()
os._exit(0)

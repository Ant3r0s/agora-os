"""Ratón de mentira: solo dentro del escritorio de pruebas."""
import os,subprocess
from gi.repository import Gio,GLib
class Raton:
    def __init__(s):
        s.bus=Gio.bus_get_sync(Gio.BusType.SESSION)
        got,fds=s.bus.call_with_unix_fd_list_sync('org.kde.KWin','/org/kde/KWin/EIS/RemoteDesktop','org.kde.KWin.EIS.RemoteDesktop','connectToEIS',GLib.Variant('(i)',(3,)),None,0,4000,None,None)
        fd=fds.get(got.unpack()[0]);
        s.p=subprocess.Popen(['bash','-c',f'exec raton 3<&{fd}'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,pass_fds=(fd,));print('ratón',s.p.stdout.readline().strip(),flush=True)
    def say(s,t):s.p.stdin.write(t+'\n');s.p.stdin.flush()
    def at(s):
        from bridge import run
        return run('return [workspace.cursorPos.x,workspace.cursorPos.y];')
    def go(s,x,y,wait,steps=10,pause=12):
        """En pasos cortos, como una mano. KWin frena en el borde entre pantallas: se insiste."""
        for _ in range(4):
            ax,ay=s.at()
            if abs(x-ax)+abs(y-ay)<3:break
            for k in range(steps):s.say(f'm {(x-ax)/steps} {(y-ay)/steps}');wait(pause)
            wait(60)
    def click(s,right=False):s.say('c %d'%(0x111 if right else 0x110))

    def drag(s,a,b,wait):
        """Agarrar en a y soltar en b, despacio."""
        s.go(*a,wait);s.say('d 272');wait(120);s.go(*b,wait,24,25);wait(250);s.say('u 272');wait(300)

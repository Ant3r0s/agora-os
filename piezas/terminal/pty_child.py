"""Establece la terminal de control fuera del proceso Qt multihilo."""
import fcntl,os,sys,termios
fcntl.ioctl(0,termios.TIOCSCTTY,0)
os.tcsetpgrp(0,os.getpgrp())
args=sys.argv[1:]
if args[:1]==['--']:args=args[1:]
os.execvpe(args[0],args,os.environ)

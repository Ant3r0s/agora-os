import sys,time,faulthandler;sys.path[:0]=['/tmp/caja',__import__('os').path.expanduser('~/.local/share/taller')]
faulthandler.dump_traceback_later(12,exit=True)
from raton import Raton
time.sleep(3)
r=Raton();print('en',r.at(),flush=True)
r.go(300,200,lambda ms:time.sleep(ms/1000));print('va',r.at(),flush=True)
r.go(300,900,lambda ms:time.sleep(ms/1000));print('abajo',r.at(),flush=True)

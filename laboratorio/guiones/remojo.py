import sys;sys.path.insert(0,'/tmp/caja')
from base import *
P=['control','workspace','agents','chat','apps','palette','system','settings','routines','advanced','mine','extras','taller','juegos','calendar','timeline','clima','guide','overview','windows','workspace']
S=['lazos','red','colores','cables','reserva','medico','pedidos','aduana','paloma','museo','bluetooth']
def pg(k):
    def f(h):
        for w in h.windows:w.page(k)
        return 700
    return f
def sh(k):
    def f(h):
        for w in h.windows:w.open_compa(k)
        return 700
    return f
go([('',pg(k)) for k in P]+[('',sh(k)) for k in S],300)

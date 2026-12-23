"""Envía amplitudes y, al minimizar, el fragmento hablado al avatar. El reloj de salida lo da GStreamer."""
from array import array
import os,math,socket,time,wave,json
from pathlib import Path
ADDRESS=str(Path(os.environ['XDG_RUNTIME_DIR'])/'nimbo-boca.sock')

def levels(path):
    out=[]
    with wave.open(str(path),'rb') as f:
        if f.getsampwidth()!=2:raise ValueError('PCM 16')
        n=round(f.getframerate()*.04)
        while data:=f.readframes(n):
            audio=array('h',data)
            out.append(math.sqrt(sum(x*x for x in audio)/len(audio)))
    peak=max(500,sorted(out)[int(.92*len(out))])
    return [round(255*min(1,max(0,(v-peak*.035)/peak)**.62)) for v in out]

def pages(text):
    import textwrap
    return textwrap.wrap(' '.join(text.split()),width=63,break_long_words=True,break_on_hyphens=False)

def play(path,stop,text='',minimized=None):
    parts=pages(text)
    total=sum(len(p)+1 for p in parts)
    def caption(i):
        if not parts or not minimized or not minimized.is_set():return b''
        k=total*i/max(1,len(curve))
        for p in parts:
            k-=len(p)+1
            if k<0:return p.encode()
        return b'' 
    import gi
    gi.require_version('Gst','1.0')
    from gi.repository import Gst
    Gst.init(None)
    curve=levels(path)
    pipe=Gst.parse_launch('filesrc name=wav ! wavparse ! audioconvert ! audioresample ! pulsesink sync=true')
    pipe.get_by_name('wav').set_property('location',str(path))
    bus=pipe.get_bus()
    deadline=time.monotonic()+max(8,len(curve)*.04+4)
    heard=False
    with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
        sock.setblocking(False)
        mark=Path(os.environ['XDG_RUNTIME_DIR'])/'nimbo-audio-activo'
        last=0
        def send(v,msg=b""):
            nonlocal last
            if time.monotonic()-last>.16:
                tmp=mark.with_suffix('.'+str(os.getpid()));tmp.write_text(json.dumps({'at':time.time()}));tmp.replace(mark);last=time.monotonic()
            try:sock.sendto(bytes([v])+msg,ADDRESS)
            except OSError:pass
        try:
            pipe.set_state(Gst.State.PLAYING)
            while not stop.is_set() and time.monotonic()<deadline:
                msg=bus.timed_pop_filtered(25*Gst.MSECOND,Gst.MessageType.ERROR|Gst.MessageType.EOS)
                if msg:
                    if msg.type==Gst.MessageType.ERROR and not heard:raise RuntimeError('Audio')
                    return
                ok,ns=pipe.query_position(Gst.Format.TIME)
                if ok and ns>=0:
                    i=int(ns//(40*Gst.MSECOND))
                    heard=heard or i>0
                    send(curve[i] if i<len(curve) else 0,caption(i))
            if not heard and not stop.is_set():raise RuntimeError('Audio')
        finally:
            pipe.set_state(Gst.State.NULL)
            send(0)
            mark.unlink(missing_ok=True)

"""Voz por mascota. Sin ventanas. Un encargo por llamada y modelos liberados al terminar."""
import argparse,json,os,signal,socket,subprocess,sys,threading,time
from pathlib import Path
R=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
PAUSED=R/'nimbo-voz-pausada'
SOCKET=R/'nimbo-mascota-voz.sock'
STATUS=R/'nimbo-sesion'
UNIT='nimbo-voz.service'
def write_state(data):
    p=STATUS.with_suffix('.'+str(os.getpid()));p.write_text(json.dumps({**data,'at':time.time(),'pid':os.getpid()}));p.replace(STATUS)
def clear_bubble():
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as s:s.sendto(bytes([0]),str(R/'nimbo-boca.sock'))
    except OSError:pass
    (R/'nimbo-invocado.json').unlink(missing_ok=True)
def pause():
    PAUSED.unlink(missing_ok=True)
    clear_bubble()
    subprocess.run(['systemctl','--user','stop',UNIT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
    from nimbo_permisos import policy
    if policy()['microfono']:subprocess.run(['systemctl','--user','start','taller-oido.service'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
    from mirada import pulse
    pulse('voz','idle','Disponible · di oye Ágora')
def packet(data,timeout=.5):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(timeout);s.connect(str(SOCKET));s.sendall(json.dumps(data).encode()+b'\n')
        return json.loads(s.recv(4096))
def invoke(command='',explicit=True):
    from nimbo_permisos import require
    require('microfono','Invocación por voz')
    if explicit:
        PAUSED.unlink(missing_ok=True)
        subprocess.run(['systemctl','--user','start','taller-oido.service'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
    try:reply=packet({'op':'start','text':command})
    except OSError:
        subprocess.run(['systemctl','--user','start',UNIT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
        until=time.monotonic()+7
        while time.monotonic()<until:
            try:reply=packet({'op':'start','text':command});break
            except OSError:time.sleep(.12)
        else:raise RuntimeError('No se pudo iniciar la voz de Ágora.')
    return reply.get('accepted',False)
def stop_words(text):
    import unicodedata,re
    s=''.join(c for c in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(c))
    s=' '.join(re.findall(r'[a-z]+',s))
    return s in {'silencio','para','parate','callate','basta','cancela','cancelar','detente','adios','hasta luego','para nimbo','silencio nimbo','nimbo silencio','nimbo para','adios nimbo','deja de escuchar','cierra nimbo','cierra la conversacion','apaga la voz'}
def ignored(text):
    return not text.strip() or text.strip().lower().strip(' [].()') in {'silencio','silence','no speech','sin voz','musica','music'}
class Event:
    def __init__(self,fn=lambda *_:None):self.emit=fn
class Session:
    def __init__(self):
        from assistant import Engine
        self.busy=False;self.label='En espera';self.mode='idle';self.worker=None;self.ending=False;self.idle_since=time.monotonic();self.error=False
        self.signals=type('Signals',(),{})()
        for name in ['piece','finished']:setattr(self.signals,name,Event())
        self.signals.status=Event(self.status);self.signals.transcript=Event();self.signals.error=Event(self.failure)
        self.engine=Engine(self.signals);self.engine.minimized=threading.Event();self.engine.minimized.set();self.engine.capture_timeout=8
    def status(self,label):
        self.label=label[:140];self.mode='listen' if label.startswith('Escuchando') else 'work'
    def failure(self,msg):
        self.error=True;self.label='No pude completar el encargo';self.mode='error'
    def cleanup(self):
        self.engine.interrupt(unload=True)
        self.engine.terminate(self.engine.server);self.engine.server=None
        for p in list(self.engine.processes):self.engine.forget_process(p)
        unit=getattr(self.engine,'vision_unit',None)
        if unit:
            subprocess.run(['systemctl','--user','stop',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
            self.engine.vision_unit=None
    def start(self,text):
        if self.busy:return False
        from aviso_invocacion import cue
        self.busy=True;self.error=False;self.engine.stop_event.clear();self.status('Escuchando…' if not text else 'Preparando el encargo…')
        write_state({'busy':True,'mode':self.mode,'label':self.label})
        cue()
        def work():
            from assistant import preferred_model
            from PyQt6.QtCore import QSettings
            try:
                if not text:
                    time.sleep(.32)
                    try:q=self.engine.transcribe()
                    except ValueError:
                        self.label='No te he oído. Vuelve a llamarme.';return
                else:q=text.strip()
                if stop_words(q):
                    self.label='Conversación terminada';self.ending=True;return
                if ignored(q):self.label='No te he oído. Vuelve a llamarme.';return
                self.engine.check()
                self.signals.transcript.emit(q)
                from nimbo_routing import selected
                requested=selected()
                model=requested if str(requested).startswith(('cloud:','claude')) or requested=='codex' else 'codex'
                voice=QSettings('Taller','Voz').value('timbre','cobre')
                self.engine.process(q,model,True,'no-context',voice if voice in ('cobre','arcilla','original') else 'cobre')
                self.label='Listo' if not self.error else self.label
            except Exception:
                self.label='No pude completar el encargo';self.mode='error'
            finally:
                self.cleanup();self.busy=False;self.idle_since=time.monotonic()
                if not self.error:self.mode='idle'
                write_state({'busy':False,'mode':self.mode,'label':self.label})
                clear_bubble()
        self.worker=threading.Thread(target=work,daemon=True);self.worker.start();return True
    def run(self):
        import select
        SOCKET.unlink(missing_ok=True)
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(SOCKET));os.chmod(SOCKET,0o600);server.listen(4)
            try:
                last=0
                while not self.ending:
                    now=time.monotonic()
                    if not self.busy and now-self.idle_since>45:break
                    if now-last>.35:
                        write_state({'busy':self.busy,'mode':self.mode,'label':self.label});last=now
                        if self.busy:
                            from mirada import pulse
                            pulse('voz',self.mode,self.label)
                    if not select.select([server],[],[],.1)[0]:continue
                    peer,_=server.accept()
                    with peer:
                        peer.settimeout(.4)
                        try:
                            raw=b''
                            while b'\n' not in raw and len(raw)<8000:
                                chunk=peer.recv(4096)
                                if not chunk:break
                                raw+=chunk
                            data=json.loads(raw);op=data.get('op')
                            if op=='start' and isinstance(data.get('text',''),str):ok=self.start(data.get('text','')[:1800])
                            elif op=='stop':self.ending=True;ok=True
                            else:ok=False
                            peer.sendall(json.dumps({'accepted':ok,'busy':self.busy}).encode())
                        except (OSError,ValueError,TypeError):pass
            finally:
                self.cleanup();self.engine.history.clear();clear_bubble();SOCKET.unlink(missing_ok=True);STATUS.unlink(missing_ok=True)
                from mirada import pulse
                pulse('voz','idle','Disponible · di oye Ágora')
def main():
    p=argparse.ArgumentParser();p.add_argument('--servidor',action='store_true');p.add_argument('--parar',action='store_true');p.add_argument('--invocar',action='store_true');a=p.parse_args()
    if a.parar:pause()
    elif a.servidor:
        session=Session()
        def end(*_):session.ending=True;session.engine.interrupt(unload=True)
        signal.signal(signal.SIGTERM,end);signal.signal(signal.SIGINT,end)
        session.run()
    else:invoke()
if __name__=='__main__':main()

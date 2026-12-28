"""Señal local de activación. Datos efímeros y sonido generado, sin red."""
import json,os,math,wave,struct,time,subprocess
from pathlib import Path
R=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
MARK=R/'nimbo-invocado.json'
def cue():
    stamp=time.time()
    try:
        if stamp-json.loads(MARK.read_text())['at']<2:return
    except (OSError,ValueError,KeyError):pass
    data={'at':stamp}
    tmp=R/('nimbo-invocado-'+str(os.getpid()));tmp.write_text(json.dumps(data));tmp.replace(MARK)
    audio=R/'nimbo-confirmacion.wav'
    if not audio.exists():
        samples=[];rate=24000
        for i in range(6000):
            t=i/rate;env=min(1,t/.016)*max(0,1-t/.25)**1.6
            f=740 if t<.10 else 988
            samples.append(struct.pack('<h',int(4300*env*math.sin(2*math.pi*f*t))))
        with wave.open(str(audio),'wb') as w:w.setparams((1,2,rate,0,'NONE',''));w.writeframes(b''.join(samples))
    subprocess.Popen(['notify-send','-a','Ágora','-t','1800','-h','string:x-canonical-private-synchronous:nimbo-llamada','Te escucho…'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    from mirada import pulse
    pulse('ojo','listen','Te escucho…')
    subprocess.Popen(['pw-play',str(audio)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

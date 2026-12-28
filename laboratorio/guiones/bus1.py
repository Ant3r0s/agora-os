import re
src=open('/tmp/caja/concha1.py').read().split("osd('volumeChanged'")[0];exec(src)
time.sleep(3);m=subprocess.run(['timeout','1','dbus-monitor','--session'],capture_output=True,text=True).stdout
import collections;L=[l for l in m.split('\n') if l.startswith(('method','signal','error'))];print(len(L));[print(n,l) for l,n in collections.Counter(re.sub(r'(time|serial|reply_serial)=\S+','',l) for l in L).most_common(8)]

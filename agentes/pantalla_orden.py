"""Rutas explícitas al panel visual. La orden viaja por stdin."""
import re,subprocess,sys
from pathlib import Path
def abrir(text):
    text=re.sub(r"^(?:oye[, ]+)?nimbo[, ]+","",text.strip(),flags=re.I)
    m=re.fullmatch(r"(?:(?:mira|controla|abre|ver|mu[eé]strame) (?:mi |la )?pantalla|(?:en (?:mi |la )?)?pantalla|control visual|modo visual)\b[ ,.:;-]*(.*)",text,re.I)
    if m:goal=m[1].strip()
    elif re.match(r"^(?:(?:haz |da )?(?:doble )?(?:clic|click) (?:en|sobre) |mueve el rat[oó]n |pulsa (?:el bot[oó]n|en) )",text,re.I):goal=text
    else:return False
    p=subprocess.Popen([sys.executable,str(Path(__file__).with_name("piloto.py")),"--goal"],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,start_new_session=True)
    p.stdin.write(goal[:700].replace("\n"," ").encode()+b"\n");p.stdin.close()
    return True

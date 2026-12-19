"""Comentario efímero. Solo admite categorías de actividad y cantidades."""
import json,os,signal,sys,urllib.request,re
from pathlib import Path
CATEGORIES=['escritorio','navegación web','programación','archivos','música','vídeo','diseño','lectura','documentos','chat','otra aplicación']
def generar(category,minutes,count,monitors,previous):
    from assistant import Signals,Engine,available_mib
    if category not in CATEGORIES or available_mib()<2150:return ''
    e=Engine(Signals())
    try:
        e.load_model('qwen2')
        msg=f'Eres Nimbo, una mascota de escritorio con patitas. Comenta con humor suave en español qué te inspira esta situación. Una broma muy corta de 4 a 7 palabras, termina con signo de puntuación, coloquial, original, sin emojis ni comillas. Sin inventar detalles ni acciones. Actividad: {category}. Minutos en esa categoría: {minutes}. Ventanas: {count}. Pantallas: {monitors}. Evita repetir: {previous[:65]}'
        req=e.request({'messages':[{'role':'user','content':msg}],'max_tokens':90,'temperature':.85,'response_format':{'type':'json_schema','json_schema':{'name':'voz','schema':{'type':'object','properties':{'frase':{'type':'string','maxLength':62}},'required':['frase'],'additionalProperties':False}}}})
        with urllib.request.urlopen(req,timeout=42) as r:
            line=json.loads(json.load(r)['choices'][0]['message']['content'])['frase'].strip().strip('"«»')
        line=re.sub('^Nimbo: *','',line,flags=re.I)
        if not re.fullmatch(r'[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 .¿?¡!,…:—«»-]+',line) or not 6<=len(line)<=65 or line==previous or re.search(r'https?|[@#*<>\n]|[0-9]{5}',line):return ''
        return line
    finally:e.terminate(e.server)
if __name__=='__main__':
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(1))
    os.nice(12)
    print(generar(*json.loads(sys.stdin.readline())))

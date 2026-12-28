"""Métricas locales por modelo y tipo de tarea. Nunca guarda prompts o respuestas."""
import sqlite3,time,math,os,threading
CURRENT=threading.local()
from pathlib import Path
FILE=Path.home()/'.local/state/nimbo/rendimiento.db'
def connect():
    FILE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=sqlite3.connect(FILE,timeout=3)
    c.execute('create table if not exists medidas(model text,kind text,at real,ok int,seconds real,tokens int,cost real,quality real,why text)')
    return c
def record(model,kind,ok,seconds=0,tokens=0,cost=0,quality=.5,why=''):
    with connect() as c:
        row=c.execute('insert into medidas values(?,?,?,?,?,?,?,?,?)',(model,kind,time.time(),int(ok),seconds,tokens,cost,quality,why[:55]))
        CURRENT.last=row.lastrowid
        c.execute('delete from medidas where rowid not in (select rowid from medidas order by at desc limit 700)')
def score(model,kind,baseline):
    if not FILE.exists():return baseline,'sin mediciones'
    with connect() as c:
        rows=c.execute('select at,ok,seconds,quality,why from medidas where model=? and kind=? order by at desc limit 12',(model,kind)).fetchall()
    if not rows:return baseline,'sin mediciones para esta tarea'
    ok=sum(r[1] for r in rows);n=len(rows)
    sec=sum(min(100,r[2]) for r in rows if r[1])/max(1,ok)
    quality=sum(r[3] for r in rows if r[1])/max(1,ok)
    value=(ok+1)/(n+2)*2+quality*.9-sec/90+baseline*.15
    if not rows[0][1] and time.time()-rows[0][0]<240:value-=3
    return value,f'{ok}/{n} respuestas válidas, {sec:.1f} s de media'
def ranking(kind,candidates):
    values=[(score(m,kind,1-i*.1),m) for i,m in enumerate(candidates)]
    return [m for _,m in sorted(values,key=lambda v:v[0][0],reverse=True)]
def report():
    if not FILE.exists():return 'Aún no hay mediciones.'
    with connect() as c:
        keys=c.execute('select distinct model,kind from medidas').fetchall()
    return '\n'.join(f'{k} · {m} · {score(m,k,1)[1]}' for m,k in keys)
def history_messages(history):
    out=[]
    for m in (history or [])[-8:]:
        if m.get('role') in ('user','assistant') and isinstance(m.get('content'),str):out.append({'role':m['role'],'content':m['content'][:3000]})
    while sum(len(m['content']) for m in out)>12000 and len(out)>2:out=out[2:]
    while out and out[0]['role']!='user':out.pop(0)
    return out

def feedback(row,good):
    if not row:return False
    with connect() as c:
        return bool(c.execute('update medidas set quality=?,why=? where rowid=?',(1 if good else 0,'valoración del usuario',row)).rowcount)

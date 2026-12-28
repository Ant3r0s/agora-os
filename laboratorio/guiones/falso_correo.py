"""IMAP y SMTP de mentira, para probar el correo sin red. Guarda en memoria."""
import re,socketserver,threading,time,email.utils
from email.message import EmailMessage
class Caja:
    def __init__(s):s.f={'INBOX':[],'Enviados':[],'Papelera':[],'Spam':[],'Archivo':[],'A&AOk-reo/Cole':[]};s.n=100;s.sent=[];s.log=[];s.lock=threading.RLock()
    def add(s,f,raw,flags=()):
        with s.lock:s.n+=1;s.f[f].append({'uid':s.n,'raw':raw,'flags':set(flags),'at':time.time()});return s.n
class Reparto:
    # la caja de quien ha entrado; si no tiene una propia, la común
    def __getattr__(s,k):return getattr(cajas.get(getattr(quien,'es',''),comun),k)
    def __setattr__(s,k,v):setattr(cajas.get(getattr(quien,'es',''),comun),k,v)
comun=Caja();cajas={};quien=threading.local();box=Reparto()
ROLE={'Enviados':'\\Sent','Papelera':'\\Trash','Spam':'\\Junk','Archivo':'\\Archive'}
class I(socketserver.StreamRequestHandler):
    def w(s,t):s.wfile.write(t if isinstance(t,bytes) else (t+'\r\n').encode())
    def un(s,t):t=t.strip();return t[1:-1].replace('\\"','"') if t.startswith('"') else t
    def pick(s,part,rows):
        out=[]
        for p in part.split(','):
            a,_,b=p.partition(':');a=int(a);b=10**9 if b=='*' else int(b or a);out+=[m for m in rows if min(a,b)<=m['uid']<=max(a,b)]
        return out
    def handle(s):
        s.cur=None;s.w('* OK listo')
        while True:
            line=s.rfile.readline()
            if not line:return
            line=line.decode('utf-8','replace').rstrip('\r\n');lit=b''
            m=re.search(r'\{(\d+)\}$',line)
            if m:s.w('+ sigue');lit=s.rfile.read(int(m[1]));s.rfile.readline();line=line[:m.start()]
            tag,_,rest=line.partition(' ');cmd,_,arg=rest.partition(' ');cmd=cmd.upper();box.log.append(rest[:80] if cmd!='LOGIN' else 'LOGIN')
            if cmd=='UID':sub,_,arg=arg.partition(' ');cmd='UID '+sub.upper()
            with box.lock:
                try:r=s.do(cmd,arg,lit)
                except Exception as e:r=f'BAD {e!r}'
            s.w(f'{tag} {r or "OK hecho"}')
            if cmd=='LOGOUT':return
    def do(s,cmd,arg,lit):
        if cmd=='CAPABILITY':s.w('* CAPABILITY IMAP4rev1 MOVE UIDPLUS')
        elif cmd=='LOGIN':
            quien.es=s.un(arg.split(' ')[0])
            if 'buena' not in arg:return 'NO mal'
        elif cmd=='LIST':
            for n in box.f:s.w(f'* LIST ({ROLE.get(n,"")}) "/" "{n}"')
        elif cmd=='SELECT':
            s.cur=s.un(arg)
            if s.cur not in box.f:return 'NO no existe'
            s.w(f'* {len(box.f[s.cur])} EXISTS');s.w('* OK [UIDVALIDITY 7] x')
        elif cmd=='UID SEARCH':
            rows=box.f[s.cur]
            if 'UNSEEN' in arg:rows=[m for m in rows if '\\Seen' not in m['flags']]
            elif 'TEXT' in arg:rows=[m for m in rows if lit.lower() in m['raw'].lower()]
            elif 'Message-ID' in arg:
                i=re.search(r'"(.*?)"',arg)[1];rows=[m for m in rows if i.encode() in m['raw']]
            s.w('* SEARCH '+' '.join(str(m['uid']) for m in rows))
        elif cmd=='UID FETCH':
            part,_,what=arg.partition(' ')
            for k,m in enumerate(box.f[s.cur],1):
                if m not in s.pick(part,box.f[s.cur]):continue
                fl=f'FLAGS ({" ".join(sorted(m["flags"]))})'
                if 'HEADER' in what:
                    h=m['raw'].split(b'\n\n')[0].split(b'\r\n\r\n')[0]+b'\r\n\r\n';d=time.strftime('%d-%b-%Y %H:%M:%S +0000',time.gmtime(m['at']))
                    s.w(f'* {k} FETCH (UID {m["uid"]} RFC822.SIZE {len(m["raw"])} INTERNALDATE "{d}" BODY[HEADER.FIELDS (X)] {{{len(h)}}}\r\n'.encode()+h+f' {fl})\r\n'.encode())
                elif 'BODY' in what:s.w(f'* {k} FETCH (UID {m["uid"]} BODY[] {{{len(m["raw"])}}}\r\n'.encode()+m['raw']+b')\r\n')
                else:s.w(f'* {k} FETCH (UID {m["uid"]} {fl})')
        elif cmd=='UID STORE':
            part,op,fl=arg.split(' ',2)
            for m in s.pick(part,box.f[s.cur]):
                x=set(fl.strip('()').split());m['flags']=m['flags']|x if op[0]=='+' else m['flags']-x
        elif cmd=='UID MOVE':
            part,to=arg.split(' ',1);to=s.un(to)
            for m in s.pick(part,list(box.f[s.cur])):box.f[s.cur].remove(m);box.n+=1;box.f[to].append({**m,'uid':box.n})
        elif cmd=='APPEND':box.add(re.match(r'"(.*?)"',arg)[1],lit,('\\Seen',))
        elif cmd=='LOGOUT':s.w('* BYE')
class S(socketserver.StreamRequestHandler):
    def handle(s):
        w=lambda t:s.wfile.write((t+'\r\n').encode());w('220 hola');to=[]
        while True:
            l=s.rfile.readline().decode('utf-8','replace').strip();u=l.upper()
            if not l:return
            if u.startswith('EHLO'):w('250-yo');w('250 AUTH PLAIN LOGIN')
            elif u.startswith('AUTH'):w('235 ok')
            elif u.startswith('RCPT'):to.append(l);w('250 ok')
            elif u=='DATA':
                w('354 va');d=b''
                while True:
                    x=s.rfile.readline()
                    if x==b'.\r\n':break
                    d+=x
                box.sent.append((to,d));w('250 ok')
            elif u=='QUIT':w('221 adios');return
            else:w('250 ok')
class T(socketserver.ThreadingTCPServer):allow_reuse_address=True;daemon_threads=True
def start():
    for h,p in((I,1143),(S,1025)):threading.Thread(target=T(('127.0.0.1',p),h).serve_forever,daemon=True).start()
def letter(de,asunto,texto,html='',ident='',refs='',files=(),extra=()):
    m=EmailMessage();m['From']=de;m['To']='yo@localhost.test';m['Subject']=asunto;m['Date']=email.utils.localtime();m['Message-ID']=ident or email.utils.make_msgid(domain='x.es')
    if refs:m['References']=refs;m['In-Reply-To']=refs.split()[-1]
    for k,v in extra:m[k]=v
    m.set_content(texto)
    if html:m.add_alternative(html,subtype='html')
    for n,d in files:m.add_attachment(d,maintype='application',subtype='pdf' if n.endswith('pdf') else 'octet-stream',filename=n)
    return m.as_bytes()
def seed():
    box.add('INBOX',letter('Taller Pérez <taller@perez.es>','Presupuesto de la caldera','Hola:\nSon 182,40 €. ¿Te va bien el jueves?\nhttps://perez.es/presupuesto\n',ident='<a1@perez.es>',files=[('presupuesto.pdf',b'%PDF-1.4 x'),('../../malo.sh',b'#!/bin/sh')]))
    box.add('INBOX',letter('Taller Pérez <taller@perez.es>','Re: Presupuesto de la caldera','Al final el viernes.\n> lo que dijiste\n',ident='<a3@perez.es>',refs='<a1@perez.es> <a2@localhost.test>'))
    box.add('INBOX',letter('"BBVA soporte@bbva.es" <x@raro.ru>','Tu cuenta está bloqueada','Entra ya',html='<html><head><script>alert(1)</script><meta http-equiv=refresh content="0;url=http://malo.ru"></head><body onload="x()"><h1 style="color:#a00">Aviso</h1><a href="http://malo.ru/x">https://www.bbva.es/entrar</a><img src="http://malo.ru/pixel.gif"><form action="http://malo.ru"><input name=clave></form></body></html>',extra=[('Authentication-Results','mx; dmarc=fail')]))
    for k in range(24):box.add('INBOX',letter(f'Lucía Gómez {k} <lucia{k}@casa.es>',f'Fotos del viaje número {k}','Te paso las fotos. '*9),('\\Seen',) if k%3 else ())
    box.add('INBOX',letter('Boletín <no-reply@boletin.com>','Novedades de diciembre','Novedades',html='<table width=100% bgcolor=#ffe8d6><tr><td><h2>Novedades de diciembre</h2><p>Un boletín con <b>color</b> y su botón.</p><a href="https://boletin.com" style="background:#e0603a;color:#fff;padding:10px 18px;border-radius:8px">Leer más</a></td></tr></table>',extra=[('List-Unsubscribe','<https://boletin.com/baja?u=1>')]))

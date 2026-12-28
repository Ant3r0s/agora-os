ses=f'{P}/session/x/z';c=[]
bus.call(K,P,I,'CreateSession',V('(oosa{sv})',(f'{P}/request/x/a',ses,'x',{})),None,0,9000,None,lambda b,x:None);T(400)
bus.call(K,P,I,'SelectSources',V('(oosa{sv})',(f'{P}/request/x/b',ses,'x',{'types':V('u',3)})),None,0,9000,None,lambda b,x:None);T(400)
bus.call(K,P,I,'Start',V('(oossa{sv})',(f'{P}/request/x/c',ses,'x','',{})),None,0,60000,None,lambda b,x,c=c:c.append(b.call_finish(x).unpack()));T(3500)
r.go(478,590,T);r.click()
for k in range(3):
    T(1700)
    for w in h.windows:foto.shot(f'kde{k}-{w.output_name}',w.output_name)
print('ventanas',[(m.get('app'),m.get('screen'),m.get('title')) for m in h.native.clients.values()],c)

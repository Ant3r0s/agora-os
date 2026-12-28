P1,P2_,UNO,KEEP,OTRA,NO,SI=(545,335),(820,335),(600,506),(411,554),(478,590),(807,590),(918,590)
ask('nada-elegido',[SI])
rd=ask('hdmi',[P2_,KEEP,SI]);print('guardado',rd is not None)
if rd:
    sys.path.insert(0,L);import portal_pantalla as pp;print('se entiende',pp.unpack(bytes(rd.get_child_value(2).get_variant().unpack())))
    ask('otra-vez',[],rd)
    ask('falta',[],V('(suv)',('KDE',1,V('ay',pp.pack(['9000x0'],[])))))

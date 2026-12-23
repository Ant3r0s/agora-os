function open(page){callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Open',page);}
registerShortcut('NimboCentro','Nimbo · Centro de mando','Meta+Space',()=>open('control'));
registerShortcut('NimboAplicaciones','Nimbo · Aplicaciones','Meta+A',()=>open('apps'));
registerShortcut('NimboConversacion','Nimbo · Conversación','Meta+N',()=>open('chat'));
registerShortcut('NimboVentanas','Nimbo · Ventanas abiertas','Meta+W',()=>open('windows'));

registerShortcut('NimboEspacios','Nimbo · Espacios de aplicaciones','Meta+E',()=>open('overview'));

registerShortcut('NimboTexto','Nimbo · Copiar texto de la pantalla','Meta+Shift+T',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','CopyText'));

registerShortcut('NimboBuscar','Nimbo · Buscar y hacer','Meta+K',()=>open('palette'));

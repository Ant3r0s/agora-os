function open(page){callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Open',page);}
registerShortcut('NimboCentro','Nimbo · Centro de mando','Meta+Space',()=>open('control'));
registerShortcut('NimboAplicaciones','Nimbo · Aplicaciones','Meta+A',()=>open('apps'));
/* La tecla Windows sola. Se la cede Plasma con tecla_windows.py, que también sabe devolvérsela. */
registerShortcut('NimboCajon','Ágora · Aplicaciones con la tecla Windows','Meta',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Cajon'));
registerShortcut('NimboConversacion','Nimbo · Conversación','Meta+N',()=>open('chat'));
registerShortcut('NimboVentanas','Nimbo · Ventanas abiertas','Meta+W',()=>open('windows'));

registerShortcut('NimboEspacios','Nimbo · Espacios de aplicaciones','Meta+E',()=>open('overview'));

registerShortcut('NimboTexto','Nimbo · Copiar texto de la pantalla','Meta+Shift+T',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','CopyText'));

registerShortcut('NimboClavar','Ágora · Clavar un trozo de pantalla','Meta+Shift+V',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','clavar'));
registerShortcut('NimboRecoger','Ágora · Recuperar la última ventana cerrada','Meta+Shift+Z',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','recoger'));
registerShortcut('NimboZonas','Ágora · Zonas: varias ventanas a la vez','Meta+Z',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','zonas'));
registerShortcut('NimboBandeja','Ágora · La bandeja: juntar cosas de varios programas','Meta+Shift+B',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','bandeja'));
registerShortcut('NimboContigo','Ágora · Contigo: la IA ve lo que tienes delante','Meta+Shift+I',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','contigo'));
registerShortcut('NimboCaptura','Ágora · Capturar una zona','Meta+Shift+S',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','captura'));
registerShortcut('NimboFoto','Ágora · Capturar, con Impr Pant','Print',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','captura'));
registerShortcut('NimboFotoZona','Ágora · Capturar una zona, con Impr Pant','Meta+Shift+Print',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','captura'));
registerShortcut('NimboFotoToca','Ágora · Capturar la ventana que toques','Meta+Ctrl+Print',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','captura'));
registerShortcut('NimboFotoPantalla','Ágora · Capturar la pantalla entera','Shift+Print',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','captura:pantalla'));
registerShortcut('NimboFotoVentana','Ágora · Capturar la ventana de delante','Meta+Print',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','captura:ventana'));
registerShortcut('NimboLupa','Ágora · La lupa: rodea algo y se convierte en lo que es','Meta+Shift+L',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','lupa'));
registerShortcut('NimboSubtitulos','Ágora · Subtítulos de lo que suena','Meta+Shift+U',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','subtitulos'));
registerShortcut('NimboDibujar','Ágora · Dibujar en la pantalla','Meta+Shift+D',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','dibujar'));
registerShortcut('NimboColor','Ágora · Cuentagotas','Meta+Shift+C',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','color'));

/* Colocar ventanas: antes eran de KWin, que no sabe del marco de vidrio. Las teclas las reparte atajos_kde.py (--deshacer las devuelve). */
registerShortcut('NimboLadoIzquierda','Ágora · La ventana, a la izquierda','Meta+Left',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','lado:izquierda'));
registerShortcut('NimboLadoDerecha','Ágora · La ventana, a la derecha','Meta+Right',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','lado:derecha'));
registerShortcut('NimboLadoArriba','Ágora · La ventana, arriba o entera','Meta+Up',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','lado:arriba'));
registerShortcut('NimboLadoAbajo','Ágora · La ventana, abajo','Meta+Down',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','lado:abajo'));
registerShortcut('NimboEscritorio','Ágora · Enseñar el escritorio, y vuelta','Meta+D',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','despeja'));
registerShortcut('NimboReparto','Ágora · Zonas, desde donde estaba el mosaico','Meta+T',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','zonas'));
registerShortcut('NimboEspacioAntes','Ágora · Al espacio anterior','Meta+Ctrl+Left',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','espacio:-1'));
registerShortcut('NimboEspacioDespues','Ágora · Al espacio siguiente','Meta+Ctrl+Right',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','espacio:1'));
registerShortcut('NimboCopiado','Ágora · Lo que has copiado','Meta+V',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Ir','pagina:taller/copiado'));
for(let n=1;n<10;n++)registerShortcut('NimboBarra'+n,'Ágora · El programa '+n+' de la barra','Meta+'+n,()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','barra:'+n));

/* Lo que abría KDE con estas teclas lo abre Ágora. Las segundas teclas de cada una las pone atajos_kde.py. */
registerShortcut('NimboTerminal','Ágora · Terminal','Ctrl+Alt+T',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','abre:terminal'));
registerShortcut('NimboBaja','Ágora · La terminal que baja','F12',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','baja'));
registerShortcut('NimboMonitor','Ágora · Monitor','Meta+Esc',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','abre:monitor'));
registerShortcut('NimboAjustes','Ágora · Ajustes','Meta+I',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','abre:ajustes'));
registerShortcut('NimboPantallas','Ágora · Pantallas','Meta+P',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','abre:pantallas'));
registerShortcut('NimboEmojis','Ágora · Emojis','Meta+.',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','abre:emojis'));
registerShortcut('NimboMenu','Ágora · El menú de la ventana','Alt+F3',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','menu'));
registerShortcut('NimboGrabar','Ágora · Grabar una zona, y parar','Meta+R',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','graba:zona'));
registerShortcut('NimboGrabarPantalla','Ágora · Grabar la pantalla, y parar','Meta+Alt+R',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','graba:pantalla'));
registerShortcut('NimboGrabarVentana','Ágora · Grabar la ventana de delante, y parar','Meta+Ctrl+R',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','graba:ventana'));
registerShortcut('NimboPregunta','Ágora · Buscar y hacer, desde donde estaba KRunner','Alt+Space',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Palette'));

registerShortcut('NimboGota','Ágora · La gota: qué hacer con el texto elegido','Meta+Shift+G',()=>callDBus('org.nimbo.Gota','/Gota','org.nimbo.Gota','Mostrar'));

registerShortcut('NimboBuscar','Nimbo · Buscar y hacer','Meta+K',()=>open('palette'));

/* Rescate: funciona aunque Centro no responda, porque lo ejecuta KWin y habla con systemd.
 * Primera vez, aparta Nimbo y devuelve todas las ventanas. Segunda vez, lo vuelve a encender. */
let nimboApartado=false;
function unidad(orden,nombre){callDBus('org.freedesktop.systemd1','/org/freedesktop/systemd1','org.freedesktop.systemd1.Manager',orden,nombre,'replace');}
registerShortcut('NimboRescate','Nimbo · Rescate: apartar Nimbo y recuperar las ventanas','Meta+Shift+Esc',()=>{
 nimboApartado=!nimboApartado;
 if(!nimboApartado){unidad('StartUnit','nimbo-isla.service');unidad('StartUnit','nimbo-centro.service');return;}
 unidad('StopUnit','nimbo-centro.service');unidad('StopUnit','nimbo-habitantes.service');
 unidad('StartUnit','nimbo-plasma.service');      // el escritorio de KDE, si Ágora lo tenía retirado (concha.py)
 for(const w of workspace.windowList()){
  if(!(w.normalWindow||w.dialog)||(w.skipTaskbar&&w.skipPager&&w.skipSwitcher))continue;
  w.keepAbove=false;w.keepBelow=false;w.opacity=1;w.minimized=false;w.noBorder=false;
 }
});

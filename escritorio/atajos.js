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
registerShortcut('NimboLupa','Ágora · La lupa: rodea algo y se convierte en lo que es','Meta+Shift+L',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','lupa'));
registerShortcut('NimboSubtitulos','Ágora · Subtítulos de lo que suena','Meta+Shift+U',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','subtitulos'));
registerShortcut('NimboDibujar','Ágora · Dibujar en la pantalla','Meta+Shift+D',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','dibujar'));
registerShortcut('NimboColor','Ágora · Cuentagotas','Meta+Shift+C',()=>callDBus('org.nimbo.Centro','/Centro','org.nimbo.Centro','Utensilio','color'));

registerShortcut('NimboGota','Ágora · La gota: qué hacer con el texto elegido','Meta+Shift+G',()=>callDBus('org.nimbo.Gota','/Gota','org.nimbo.Gota','Mostrar'));

registerShortcut('NimboBuscar','Nimbo · Buscar y hacer','Meta+K',()=>open('palette'));

/* Rescate: funciona aunque Centro no responda, porque lo ejecuta KWin y habla con systemd.
 * Primera vez, aparta Nimbo y devuelve todas las ventanas. Segunda vez, lo vuelve a encender. */
let nimboApartado=false;
function unidad(orden,nombre){callDBus('org.freedesktop.systemd1','/org/freedesktop/systemd1','org.freedesktop.systemd1.Manager',orden,nombre,'replace');}
registerShortcut('NimboRescate','Nimbo · Rescate: apartar Nimbo y recuperar las ventanas','Meta+Shift+Esc',()=>{
 nimboApartado=!nimboApartado;
 if(!nimboApartado){unidad('StartUnit','nimbo-centro.service');return;}
 unidad('StopUnit','nimbo-centro.service');unidad('StopUnit','nimbo-habitantes.service');
 for(const w of workspace.windowList()){
  if(!(w.normalWindow||w.dialog)||(w.skipTaskbar&&w.skipPager&&w.skipSwitcher))continue;
  w.keepAbove=false;w.keepBelow=false;w.opacity=1;w.minimized=false;w.noBorder=false;
 }
});

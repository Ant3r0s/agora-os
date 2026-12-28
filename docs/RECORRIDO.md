# Un recorrido por Ágora

![Nueve escenas: el paisaje de día y de noche, la ciudad, los sueños, dos ventanas juntas, las zonas, la Tienda y Tu día](imagenes/recorrido.webp)

Montaje con capturas del [laboratorio](../laboratorio), con datos inventados. Las de aquí abajo son de unos días antes, y algún detalle de la barra ha cambiado.

## La isla

![La búsqueda abierta, con dos avisos y accesos rápidos](imagenes/buscar.webp)

Vive arriba, en la pantalla que estás usando. Junta los avisos, la música y una lupa que busca en correos, notas, citas, contactos, fotos y archivos. También hace cosas: «apunta revisar el presupuesto», «dentista mañana a las cinco», «volumen 40». Se abre con `Meta + K`.

La luz verde avisa de que algo usa la cámara, y la naranja, el micrófono. Si la tocas, te dice qué programa es.

Y si no recuerdas cómo se llamaba, cuéntalo: «lo que pagamos por arreglar el ascensor» encuentra el acta de la reunión de vecinos.

## El taller aparte

![Un agente trabaja en su escritorio invisible y se ve en pequeño sobre su edificio](imagenes/taller.webp)

Los agentes abren aquí programas y webs sin tocar tu ratón ni tus ventanas. Lo que hacen queda en su mesa, y tú decides qué te quedas.

## El color de la canción

![La ciudad teñida con los colores de una carátula](imagenes/color-cancion.webp)

Mientras suena algo, el vidrio y la ciudad toman los colores de la carátula. Al parar, vuelven a los suyos.

## Fotos y Música

![La biblioteca de Fotos, por meses, junto a Música](imagenes/fotos-musica.webp)

## Agenda y Hoy

![El calendario del mes junto al resumen del día](imagenes/agenda-hoy.webp)

Las citas se escriben como las dirías. Una cita puede ir unida a una nota, a un correo o a una persona.

## Monitor

![Cada programa es un edificio, más alto cuanta más memoria usa](imagenes/monitor.webp)

Cada programa es un edificio: cuanta más memoria usa, más alto. Tocas uno y ves qué gasta o lo cierras.

## Gestos

![Los ocho gestos con la mano y lo que hace cada uno](imagenes/gestos.webp)

La cámara solo se enciende si activas los gestos. Pellizcando coges una ventana y te la llevas, también a la otra pantalla.

## Música

| Si quieres… | Opciones |
| --- | --- |
| Encontrar música | Busca en **Todo** o filtra por archivos de este PC, YouTube, Audius, Creative Commons (Openverse), Internet Archive o radios. La pestaña de YouTube también muestra lo más escuchado dentro de Ágora. |
| Abrir tus archivos | Abre archivos y carpetas de música. Puedes traer listas M3U/M3U8 o pegar enlaces compatibles de YouTube, Bandcamp o SoundCloud. |
| Organizar qué suena | Abre una pista o un álbum. Pon una canción a continuación o al final de la cola, salta a una pista o quítala de la cola. Hay mezcla, repetición de una pista o de toda la cola y búsqueda de canciones parecidas. |
| Guardar tus escuchas | Marca favoritos, consulta lo escuchado, crea y renombra listas o guarda la cola actual como lista. Puedes borrar el historial de escuchas manteniendo favoritos y listas. |
| Controlar la reproducción | Pausa, reanuda, ve a la pista anterior o siguiente, mueve el punto de reproducción y ajusta el volumen. Hay temporizador de 15, 30, 60 o 90 minutos y opción de apagar al final de la canción. |
| Seguir escuchando al cerrar la ventana | Puedes volver desde la Isla, las teclas multimedia y los controles compatibles con MPRIS. Con los gestos activados puedes controlar la reproducción desde la cámara. |
| Ver carátulas y letras | Muestra la carátula, abre la vista animada y sigue la letra sincronizada cuando está disponible. Con el efecto activado, la carátula puede teñir la ciudad y los vidrios. |
| Compartir entre aplicaciones | En el menú de una canción, **Llevar a** la vincula con elementos de otras aplicaciones. Puedes abrir la página de origen y guardar archivos de fuentes compatibles con esa opción. |

**Comprobado con archivos de prueba.** La biblioteca local, la reproducción con mpv, pausa y reanudación, avance, anterior y siguiente, mezcla, repetición, volumen, favoritos, historial, listas, vista de cola y letras, cierre y reapertura de la ventana y temporizador. Las fuentes en línea y la disponibilidad de letras dependen del servicio.

**Limitación comprobada.** La importación de un M3U local puede omitir pistas que la biblioteca ya tenía indexadas. En la prueba se omitieron las tres pistas de una lista ya indexada.

## Navegador

| Si quieres… | Opciones |
| --- | --- |
| Navegar y buscar | Abre páginas y ventanas, recupera una pestaña cerrada, usa atrás y adelante, recarga, busca en la página, cambia el zoom, entra en pantalla completa o guarda en PDF. Puedes elegir Google, DuckDuckGo, Brave o Wikipedia. |
| Ordenar pestañas | Agrúpalas por tema o crea grupos propios. Puedes plegarlos, mover un grupo a su ventana, guardarlo como mesa o dormir sus pestañas. También puedes mostrar dos páginas juntas, elegir cuándo dormir pestañas en segundo plano y restaurar la sesión al abrir. |
| Leer y ver vídeo | Activa modo lectura o saca el vídeo a una ventana flotante cuando la página y el motor lo permiten. |
| Guardar o importar | Consulta el historial, los marcadores y las descargas, guarda páginas en un proyecto e importa marcadores e historial de Chrome. Hay ajustes para elegir qué se recuerda y borrar el rastro local del navegador. |
| Usar el escudo | Activa la protección global o configúrala por sitio. Puedes añadir listas de anuncios y rastreadores, y ver cuántos elementos ha bloqueado en una página. |
| Usar un perfil privado | Abre una ventana con un perfil en memoria. Las descargas guardadas en disco son archivos de tu equipo. |
| Añadir extensiones o aplicaciones web | Puedes añadir extensiones compatibles desde un archivo o carpeta en un perfil que las admita. Puedes abrir una web como aplicación con su propia ventana e icono. |
| Pedir ayuda o vigilar una página | Pide ayuda con la página activa o elige varias pestañas para una misma consulta. Configura avisos de cambios en una página, un fragmento o un precio. |
| Abrir en Chrome | Usa **Abrir esta página en Chrome** cuando el sitio requiera otro navegador. El inicio de sesión de algunos servicios y ciertos vídeos protegidos dependen del sitio y del motor. |

**Comprobado con páginas de prueba.** Carga real en Qt WebEngine, dos páginas juntas, agrupación manual, modo lectura, generación de PDF, perfil privado en memoria, marcadores, historial, reglas del escudo, lectura de precios y presencia de las opciones en los menús. El vídeo flotante, la compatibilidad con extensiones concretas y las cuentas externas requieren pruebas con sus sitios y perfiles.

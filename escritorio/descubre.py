"""Descubre Ágora: la tarjeta de Tu día y, al ampliarla, el recorrido por todo el sistema, con capturas y un botón que te lleva a cada sitio.

Las capturas están en assets/descubre y se hacen con datos inventados en el escritorio de pruebas (guiones/descubre_fotos.py).
"""
import subprocess
from pathlib import Path

from PyQt6.QtCore import QEasingCurve, QPointF, QRect, QRectF, QSettings, QSize, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

import vitral_ciudad as ciudad
from isla_lupa import near, norm, words_of
from vitral_piezas import button, column, ink, label, plate, soft

SHOTS = Path(__file__).with_name('assets') / 'descubre'
KEYS = 'atajos'

# clave, nombre, icono, color, de qué va, [(qué, cómo se hace, a dónde lleva)]
CHAPTERS = (
    ('nuevo', 'Lo último que ha llegado', 'ciudad', '#ffd38a', 'Lo que quizá aún no has probado.', (
        ('Los agentes tienen su propio taller', 'Pídele a uno «hazlo en tu taller»: abre programas y webs en un escritorio invisible, sin mover tu ratón. Lo ves en pequeño sobre su edificio y aquí, en Tu día. «Parar» lo corta al momento.', 'lamina:obrador'),
        ('Buscar por lo que recuerdas', 'Escribe en la lupa «aquel papel del seguro del coche» y lo encuentra aunque el archivo se llame scan_0043. Lee tus documentos poco a poco, cuando el equipo está tranquilo.', 'lupa:aquel papel del seguro'),
        ('La IA de este PC, más lista y más ágil', 'Entiende mejor lo que le pides, contesta en unos segundos, lee documentos cortos y hace las cuentas paso a paso. Sin internet y sin cuota.', 'lamina:sinred'),
        ('Traducir sin internet', 'Entre español e inglés, al instante y sin gastar cuota: en la gota al elegir un texto, en la lupa sobre la pantalla y con «Traducir» en Correo.', 'lamina:sinred'),
        ('Una voz más natural', 'Lola o Rafael leen en voz alta y te contestan, dentro de este PC. Se escuchan y se eligen en «Sin internet».', 'lamina:sinred'),
        ('Subtítulos en español', 'Meta + Mayús + U. Si lo que suena está en inglés, sale ya traducido. Se cambia con el botón derecho en la isla.', 'util:subtitulos'),
        ('Sin internet', 'Una lámina con todo lo que este PC sabe hacer solo: lo que ocupa, cómo quitarlo y cómo olvidar lo que ha leído.', 'lamina:sinred'),
        ('Tus agentes de fuera, en la ciudad', 'Abre Claude o ChatGPT en su aplicación o en una terminal y llega un globo de vidrio. Va al edificio donde trabaja, lleva atados a sus ayudantes y levanta la mano si te espera.', 'lamina:forasteros'),
        ('La ciudad sueña', 'De noche repasa lo que sabe de ti: lo repetido, lo que no cuadra y lo que ya pasó. Si hay algo que decidir, sale una luna sobre el Archivo y una línea aquí, en Tu día.', 'lamina:suenos'),
        ('La Tienda', 'Unos 4.000 programas. Cada uno enseña cómo quedará en vidrio antes de instalarlo, y no deja quitar nada que Ágora necesite.', 'app:org.nimbo.Tienda'),
        ('El menú de la ventana', 'Alt + F3: todo lo que se puede hacer con la que tienes delante. Se recorre con las flechas.', ''),
        ('El permiso de ver la pantalla', 'Cuando un programa quiera ver o grabar tu pantalla, eliges cuál en un mapa de tus monitores, y si quieres que lo recuerde.', ''))),
    ('primeros', 'Primeros pasos', 'dia_tuyo', '#ff8f6b', 'Seis cosas y ya te mueves por todo Ágora.', (
        ('La ciudad', 'Se abre a pantalla completa con su icono de la barra: en el portátil, los edificios; en la otra pantalla, la bahía. Cada edificio es un especialista: tócalo y le pides algo al lado.', 'util:ciudad'),
        ('La barra de abajo', 'Tus programas y las estancias de Ágora. Arrastra un icono para cambiarlo de sitio. Con el botón derecho en Ciudad salen sus herramientas.', ''),
        ('La tecla Windows', 'Abre todas las aplicaciones. Otra vez, y se cierran.', 'pagina:apps'),
        ('El puntito de arriba', 'Es la lupa. Tócalo, o pulsa Meta + K, y escribe lo que buscas o lo que quieres hacer.', 'lupa:'),
        ('Volver atrás', 'La tecla Esc cierra lo que hayas abierto encima y te devuelve al escritorio.', ''),
        ('Carpetas en el escritorio', 'Botón derecho en el fondo, «Crear». Arrástralas donde quieras, también a la otra pantalla. Con el botón derecho en una: su color. El tamaño, en «Iconos del escritorio».', ''),
        ('Claro, oscuro y fondo', 'Con el botón derecho en el escritorio: día, tarde, noche o automático, y la vidriera de cada pantalla.', ''))),
    ('lupa', 'Encontrar cualquier cosa', 'capturas', '#25c0c8', 'Escribe en la lupa como se lo dirías a alguien.', (
        ('Ir a un sitio', '«wifi», «gastos», «cambiar el fondo»… Con Intro vas al primero de la lista.', 'lupa:wifi'),
        ('Encontrar algo tuyo', 'Busca a la vez en correos, notas, citas, personas, fotos, música, archivos, webs y conversaciones. Nada sale de este PC.', 'lupa:'),
        ('Contarlo como lo recuerdas', '«lo que pagamos por arreglar el ascensor», «cuando me rompí el brazo». Lo que habla de eso sale abajo, en «Habla de eso», aunque no lleve esas palabras.', 'lupa:'),
        ('Hacer algo al momento', '«apunta comprar pan», «dentista mañana a las 5», «pon jazz», «volumen 40», «escribe a Ana» o una cuenta: «12*3,5».', 'lupa:apunta '),
        ('Los avisos', 'Al tocar el puntito están todos. Toca uno para leerlo entero, quítalo, o calla los avisos una hora.', 'lupa:'),
        ('Algo que viste y no sabes dónde', 'Recuerdos mira en todo lo que has tenido delante: archivos, webs, lo copiado y la terminal.', 'lamina:recuerdos'),
        ('Lo que está en marcha', 'Copias, descargas, grabaciones y cuentas atrás se ven en la isla de arriba y en su icono de la barra.', ''))),
    ('ventanas', 'Ventanas y pantallas', 'apps', '#4f7fd6', 'Se colocan solas, y las mueves cuando quieras.', (
        ('Mover y repartir', 'Arrastra una ventana por su cabecera y las demás se recolocan. Tira de la junta entre dos para darle más sitio a una.', ''),
        ('Pedir, en cada ventana', '«Pedir» en la cabecera llama a Claude, a ChatGPT o a la IA de este PC, que ya ve esa ventana. «Mándale un correo a Ana», «búscame el contrato», «pon algo parecido».', ''),
        ('Minimizar', 'El botón «–» de la cabecera la manda a la barra. Pasa el ratón por su icono para verla en pequeño y toca para traerla. Cada botón dice su nombre al señalarlo.', ''),
        ('Maximizar', 'Doble clic en la cabecera o Meta + RePág. Lleva el ratón abajo del todo y sale la barra para restaurarla.', ''),
        ('Dos pantallas', 'El HDMI es otro escritorio, con sus ventanas y su paisaje. Pasa una ventana con ⇄ o con Meta + Mayús + flecha.', ''),
        ('Modo cine', 'Pon un vídeo a pantalla completa y la otra pantalla se apaga, vidrio a vidrio. En pausa, media luz. Lleva allí el ratón y se enciende.', 'ajustes:aspecto'),
        ('Anclar un programa', 'Botón derecho sobre él y «Anclar a la barra».', 'pagina:apps'),
        ('Zonas: varias ventanas a la vez', 'Meta + Z. Elige cuáles, también las minimizadas, y cómo se reparten: cuatro en el portátil y hasta seis en una pantalla grande.', 'util:zonas'),
        ('Una ventana cerrada sin querer', 'Al cerrarla queda un pedazo de cristal doce segundos: tócalo y vuelve. O Meta + Mayús + Z.', 'util:recoger'),
        ('Estirarlas por el borde', 'Tira de cualquier borde o esquina. Si la acercas a la barra o a las esquinas de arriba, encogen y le dejan sitio. Doble clic en el borde y vuelve a su tamaño.', ''),
        ('Cambiar de una a otra', 'Alt + Tab, sin soltar Alt. Con tres dedos hacia arriba en el panel táctil las ves todas.', ''),
        ('La pantalla que no usas', 'A los 30 segundos se despeja: la barra baja y las esquinas se van. Lleva allí el ratón y vuelve todo.', 'ajustes:aspecto'),
        ('Mesas', 'Guarda todo lo que tienes abierto con un nombre y móntalo otro día igual que estaba.', 'lamina:mesas'),
        ('La tableta, otra pantalla', 'El móvil o la tableta también pueden ser una pantalla más. En Ajustes, Pantallas, te digo lo que hace falta.', 'ajustes:pantallas'),
        ('Tres dedos en el panel táctil', 'Arriba, todas tus ventanas; abajo, el escritorio; a los lados, otro espacio; pellizcar, las zonas. Si te arrepientes a medias, suelta.', 'ajustes:aparatos'))),
    ('ia', 'Claude, ChatGPT y la IA de aquí', 'claude', '#ff8a63', 'Tres cabezas distintas y las usas igual.', (
        ('Hablar con una', 'Sus iconos están en la barra. Se abren al lado de lo que estés haciendo, y en la caja puedes adjuntar archivos.', 'lamina:claude'),
        ('«Contigo»', 'Con ese botón encendido ve la ventana que tengas delante y puede ayudarte en ella. Arriba pone cuál está viendo.', 'util:contigo'),
        ('Pedir a varias a la vez', '«Pedir», en la barra: Claude, ChatGPT o las dos. «Repartir entre la ciudad» pone a trabajar a varios especialistas. Gasta más cuota.', ''),
        ('Sin internet o sin cuota', 'La IA de este PC contesta sin que nada salga de él. Con el modo reserva entra sola cuando las otras no pueden.', 'lamina:reserva'),
        ('Su taller aparte', 'Para lo que no necesita tus ventanas, trabajan en un escritorio propio. No ve tus archivos, tus cuentas ni tus contraseñas; para llevarse algo tuyo te pregunta.', 'lamina:obrador'),
        ('Tú decides', 'Antes de tocar algo delicado te pide permiso. Lo que puede hacer cada una se cambia en Permisos.', 'pagina:routines'),
        ('Los que abres por tu cuenta', 'Claude y ChatGPT en su aplicación o en una terminal también salen en la ciudad, en globos. «Ir a su ventana» te lleva a ellos cuando están en su aplicación.', 'lamina:forasteros'),
        ('Trabajos largos', 'Déjalos en Encargos y sigue con lo tuyo. Te avisa al terminar, también por Telegram si lo tienes unido.', 'pagina:advanced/encargos'))),
    ('ciudad', 'La ciudad y sus habitantes', 'ciudad', '#7cc4f0', 'Es el mapa de lo que pasa en tu PC.', (
        ('Un especialista en cada edificio', 'Al tocarlo te propone ejemplos. Elegir uno lo deja escrito para que lo cambies: no se envía solo.', 'pagina:workspace'),
        ('Tus pedidos', 'La plaza del centro. Cada columna es algo que has pedido: tócala para ver el resultado y sus archivos.', 'lamina:pedidos'),
        ('Un edificio por proyecto', 'Añade una carpeta y levanta el suyo, con sus archivos, webs y conversaciones.', 'lamina:proyecto'),
        ('Los habitantes', 'Pasean por el escritorio. Al abrir un programa, uno se acerca y te ofrece lo último: tócalo para decir que sí. Arrástralos, o botón derecho para más.', 'pagina:extras'),
        ('Su edificio', 'Tócalo: hacerlo translúcido, moverlo, elegir hasta dónde crece, destruirlo o quitarlo. También se arrastra.', ''),
        ('Los globos', 'Son tus agentes de fuera de Ágora: naranja, Claude; verde, ChatGPT. Los pequeños son sus ayudantes. Al acabar, suben y se van.', 'lamina:forasteros'),
        ('La luna', 'La ciudad ha soñado algo. Tócala: tú eliges qué se junta, qué se olvida y qué se queda. Y se puede deshacer.', 'lamina:suenos'),
        ('Los puentes de luz', 'Unen edificios cuando unes cosas: una nota con una cita, un correo con una persona. Cuanto más los usas, más brillan.', 'lamina:lazos'))),
    ('diario', 'Ajustes, reloj, discos, pizarra…', 'ajustes', '#5a8df0', 'Lo pequeño que se usa todos los días.', (
        ('Ajustes', 'Wifi, sonido, pantallas, bloqueo, letra grande… todo en una sola ventana y con buscador.', 'app:org.nimbo.Ajustes'),
        ('Reloj', 'Alarmas, temporizador, cronómetro y la hora en otras ciudades. En la lupa escribe «temporizador 10 minutos» o «alarma a las 7» y ya está.', 'app:org.nimbo.Reloj'),
        ('Calculadora', 'Escribe la cuenta como la dirías, con porcentajes y unidades. Lo que llevas hecho queda al lado.', 'app:org.nimbo.Calculadora'),
        ('Llaves', 'Tus contraseñas, cifradas con tu sesión, y los códigos de dos pasos. Se cierra sola y lo copiado se borra a los 30 segundos.', 'app:org.nimbo.Llaves'),
        ('Compartir cerca', 'Pasa archivos a un móvil u ordenador de tu wifi, sin nube ni cuentas. En el otro lado vale LocalSend, que es gratis. Solo te ven mientras está abierta.', 'app:org.nimbo.Cerca'),
        ('Discos', 'Enchufa una memoria y arriba sale «Abrir» y «Sacar». También enseña a qué puntos puede volver el equipo si algo se rompe.', 'app:org.nimbo.Discos'),
        ('Tienda', 'Programas nuevos con su icono ya tallado en vidrio. Avisa de lo que trae cada uno y no deja quitar nada que Ágora necesite.', 'app:org.nimbo.Tienda'),
        ('El Tiempo', 'Si vas a necesitar paraguas y cómo viene la semana. El cielo del vitral es el que hay fuera.', 'app:org.nimbo.Tiempo'),
        ('Pizarra', 'Dibuja sin límites de papel. Deja quieto el lápiz al acabar un círculo y se hace redondo.', 'app:org.nimbo.Pizarra'),
        ('Emojis y símbolos', 'Escribe «risa», «flecha» o «España», tócalo y queda copiado.', 'app:org.nimbo.Emojis'),
        ('Abrir y guardar', 'Cuando un programa te pide un archivo, sale la ventana de Ágora, con miniaturas y lo último que has tocado.', ''),
        ('Imprimir y escanear', 'En el menú de cada programa de Ágora, o desde Ajustes.', 'ajustes:imprimir'),
        ('La wifi en un código', 'Para una visita: lo escanea con el móvil y entra, sin dictar la contraseña.', 'ajustes:red'),
        ('El paseo de bienvenida', 'Ver otra vez el paso a paso del primer día.', 'app:org.nimbo.Bienvenida'))),
    ('vida', 'Agenda, notas, gente y correo', 'agenda', '#ee4438', 'Cuatro programas que se conocen entre ellos.', (
        ('Agenda', 'Escribe «cena con Ana el viernes a las 21» y ya está puesta. Arrastra una cita para cambiarla de hora. Puede enseñar tu Google Calendar.', 'app:org.nimbo.Agenda'),
        ('Notas', 'Se guardan solas. Con casillas para listas, fotos dentro, y las puedes dejar flotando encima de todo.', 'app:org.nimbo.Notas'),
        ('Contactos', 'De cada persona ves sus correos, citas y notas juntos. Te propone a la gente con la que más te escribes.', 'app:org.nimbo.Contactos'),
        ('Correo', 'Todas tus cuentas en una lista. Puedes enviar más tarde, pedir que te lo recuerde y saber quién no te ha contestado.', 'app:org.nimbo.Correo'),
        ('«Llevar a…»', 'En todos ellos: convierte un correo en cita, una nota en correo o una foto en nota, y quedan unidos.', ''),
        ('Buenos días', 'La primera vez que enciendes el PC cada día: qué tienes hoy, qué quedó a medias y qué correos esperan.', 'app:org.nimbo.Hoy'))),
    ('musica', 'Música y fotos', 'musica', '#ee4f9b', 'Tuyas, y sin cuentas ni anuncios.', (
        ('El escritorio, del color de la canción', 'La ciudad, los vidrios y tus programas toman los colores de la carátula, y los habitantes la comentan y la bailan. Se quita en el botón de la hora del vidrio.', 'app:org.nimbo.Musica'),
        ('Música de todas partes', 'YouTube, Audius, radios de todo el mundo, música libre y tus archivos. Al cerrarla sigue sonando y la mandas desde la isla, junto a la lupa.', 'app:org.nimbo.Musica'),
        ('Sigue sonando', 'Puedes cerrar la ventana. Se maneja con las teclas del teclado, con la mano o escribiendo «pausa» en la lupa.', ''),
        ('Letras y parecidas', 'La letra va al compás. «Parecidas» monta una lista a partir de la que suena.', 'app:org.nimbo.Musica'),
        ('Ecualizador', 'Diez columnas de cristal que se mueven con lo que suena. En el menú «más» de Música.', 'app:org.nimbo.Musica'),
        ('Fotos', 'Por días, sitios, personas y álbumes. También busca por lo que pone dentro de la foto.', 'app:org.nimbo.Fotos'),
        ('Google Fotos', 'Dos caminos: elegir unas cuantas desde tu cuenta, o traer todo con el archivo que da Google (Takeout).', 'app:org.nimbo.Fotos'))),
    ('archivos', 'Archivos y documentos', 'archivos', '#4f9cf5', 'Guardar, ver, cambiar y volver atrás.', (
        ('Archivos', 'Tus carpetas. Espacio para echar un vistazo, y la línea de tiempo enseña cómo estaban otros días.', 'app:org.nimbo.Archivos'),
        ('Visor', 'Fotos, PDF, vídeos y documentos. Recorta, firma, subraya o une PDF.', ''),
        ('Editor', 'Para textos y código. Guarda solo y con F8 vuelves a cualquier versión.', 'app:org.nimbo.Editor'),
        ('Convertir a…', 'Botón derecho sobre uno o varios: fotos, vídeos, música y documentos. El original no se toca.', 'app:org.nimbo.Archivos'),
        ('Lo que has copiado', 'Meta + V enseña lo último que copiaste, para volver a usarlo.', 'pagina:taller/copiado'),
        ('La bandeja', 'Lleva cosas al borde izquierdo, ve a otro programa y sácalas ahí. También con Meta + Mayús + B.', 'util:bandeja'),
        ('Capturas', 'Impr Pant o Meta + Mayús + S. Con tapar, lo de debajo desaparece de verdad de la imagen.', 'util:captura'),
        ('Subtítulos de lo que suena', 'Meta + Mayús + U: un vídeo, una llamada o una radio, escritos abajo en directo, y lo que esté en inglés, en español. Lo hace este equipo y no sale nada fuera.', 'util:subtitulos'),
        ('Rodear algo de la pantalla', 'Meta + Mayús + L: una tabla se hace hoja de cálculo; un cartel, una cita; un ticket, un gasto. Y un texto en otro idioma se traduce ahí mismo, encima; el inglés, sin internet.', 'util:lupa'),
        ('Recuperar un archivo de ayer', 'La Máquina del tiempo guarda cómo estaban tus carpetas.', 'pagina:taller/tiempo'))),
    ('navegador', 'Navegador y terminal', 'navegador', '#f5b21d', 'Internet con menos ruido, y una consola que avisa.', (
        ('Sitio para la página', 'Con ☰ las pestañas se encogen. Arrastra una sobre otra para hacer un grupo con su nombre y su color.', 'app:org.nimbo.Navegador'),
        ('Navegar', 'Pestañas por grupos, dos páginas juntas, modo lectura y ventanas privadas. El escudo corta anuncios y rastreadores.', 'app:org.nimbo.Navegador'),
        ('Lo que pide Chrome', 'Google no deja entrar en tu cuenta desde aquí, y algún vídeo protegido no va. En el menú está «Abrir esta página en Chrome».', ''),
        ('Una web como programa', 'Desde el menú, y sale con su icono en la barra. Si está minimizada y le llega algo, el icono bota.', ''),
        ('Terminal', 'Antes de borrar o mover algo guarda cómo estaba, y te ofrece devolverlo. «Explicar con IA» aclara un error.', 'app:org.nimbo.Terminal'))),
    ('manos', 'Con la mano y con el móvil', 'conexiones', '#1fbf83', 'Sin tocar el teclado.', (
        ('Encender los gestos', 'Toca la hora, arriba a la derecha, y pulsa «Gestos». Sale una cámara pequeña que puedes mover y agrandar. La imagen se mira aquí y se tira.', 'util:gestos'),
        ('Los gestos', '✋ pausa · ✊ silencio · 👍 👎 volumen · ☝ a un lado cambia de canción · mano abierta a un lado cambia de escritorio.', ''),
        ('Cambian con el programa', 'En Fotos pasan de foto, en Agenda de día y en Música de canción. Es según lo que tengas delante.', ''),
        ('Mover ventanas en el aire', 'Ratón encima, junta pulgar e índice, mueve la mano y suelta.', ''),
        ('La cámara, unida a una ventana', 'Llévala al borde de una ventana y se funde con su marco, sin taparla.', 'util:gestos'),
        ('Encontrar el móvil', 'Escribe «sonar el móvil» en la lupa. Tiene que estar en la misma wifi.', 'util:movil'),
        ('El móvil como mando', 'En Extras hay un código para escanear. Desde el móvil ves la ciudad y le mandas fotos y archivos.', 'pagina:extras'),
        ('Mandar algo al móvil', 'Con la Paloma, o viéndolo en una ventana aquí mismo.', 'lamina:paloma'))),
    ('cuidar', 'Si algo va mal', 'fortaleza', '#7cc043', 'Qué mirar, en orden.', (
        ('Va lento', '¿Por qué va lento? te dice quién gasta y qué hacer.', 'pagina:taller/lento'),
        ('Un programa no responde', 'En Monitor cada programa es un edificio: cuanto más alto, más memoria. Tócalo y ciérralo.', 'app:org.nimbo.Monitor'),
        ('No veo mis ventanas', 'Meta + Mayús + Esc aparta Ágora y las devuelve todas. Otra vez, y Ágora vuelve. No cierra nada.', ''),
        ('Se llena el disco', 'Qué ocupa sitio, de mayor a menor.', 'pagina:taller/pesos'),
        ('Se te oye mal en las llamadas', 'En Sonido, «Quitar ruido y eco». Vale para cualquier programa y no sale nada del equipo.', 'ajustes:sonido'),
        ('Seguridad', 'La Fortaleza vigila el PC y la red. La luz de arriba te dice si algo usa la cámara o el micrófono.', 'pagina:legacy/panel'),
        ('Poner todo al día', 'En Tu día: qué hay nuevo, su consola y reiniciar cuando quieras.', 'pagina:control'))),
    (KEYS, 'Teclas', 'terminal', '#9b6be0', 'Meta es la tecla con el logotipo de Windows.', (
        ('Meta', 'Aplicaciones', 'pagina:apps'), ('Meta + K', 'La lupa: buscar y hacer', 'lupa:'), ('Meta + Espacio', 'Volver a Ágora', ''), ('Meta + L', 'Bloquear', ''), ('Meta + RePág', 'Maximizar la ventana', ''),
        ('Meta + Mayús + ← →', 'Pasar la ventana a la otra pantalla', ''), ('Meta + Z', 'Zonas: varias ventanas a la vez', 'util:zonas'), ('Meta + Mayús + S', 'Capturar una zona', 'util:captura'), ('Meta + Mayús + T', 'Copiar texto de la pantalla', 'util:copiar'), ('Meta + Mayús + L', 'Rodear algo y saber qué es', 'util:lupa'),
        ('Meta + Mayús + V', 'Clavar un trozo de pantalla', 'util:clavar'), ('Meta + Mayús + D', 'Dibujar en la pantalla', 'util:dibujar'), ('Meta + Mayús + C', 'Coger un color', 'util:color'), ('Meta + Mayús + B', 'La bandeja', 'util:bandeja'), ('Meta + Mayús + U', 'Subtítulos de lo que suena', 'util:subtitulos'),
        ('Alt + Tab', 'Cambiar de ventana', ''), ('Alt + F3', 'El menú de la ventana', ''), ('Meta + D', 'Ver el escritorio, y vuelta', ''), ('Meta + ← →', 'La ventana, a un lado', ''), ('Meta + V', 'Lo que has copiado', 'pagina:taller/copiado'), ('Meta + 1 … 9', 'Ese programa de la barra', ''),
        ('Meta + R', 'Grabar una zona, y parar', 'util:graba:zona'), ('Meta + Alt + R', 'Grabar la pantalla, y parar', ''), ('F12', 'La terminal que baja', 'util:baja'), ('Meta + I', 'Ajustes', 'app:org.nimbo.Ajustes'), ('Meta + Esc', 'Monitor', 'app:org.nimbo.Monitor'), ('Meta + .', 'Emojis', 'app:org.nimbo.Emojis'),
        ('Meta + Mayús + G', 'Qué hacer con el texto elegido', ''), ('Meta + Mayús + I', '«Contigo»: la IA ve lo que tienes delante', 'util:contigo'), ('Meta + Mayús + Z', 'Recuperar la última ventana cerrada', 'util:recoger'),
        ('Meta + Mayús + Esc', 'Rescate: aparta Ágora y devuelve las ventanas', ''))),
)
BY_KEY = {c[0]: c for c in CHAPTERS}


def settings():
    return QSettings('Ágora', 'Descubre')


def seen():
    rows = settings().value('vistos', [])
    return {rows} if isinstance(rows, str) else set(rows or [])


def picture(key):
    path = SHOTS / f'{key}.webp'
    return QPixmap(str(path)) if path.is_file() else QPixmap()


def go(screen, order):
    """A donde dice un paso."""
    kind, _, rest = order.partition(':')
    if kind == 'app':
        screen.hub.bridge.LaunchOn(screen.output_name, rest + '.desktop')
    elif kind == 'lupa':
        subprocess.Popen(['gdbus', 'call', '--session', '--dest', 'org.nimbo.Isla', '--object-path', '/Isla', '--method', 'org.nimbo.Isla.Buscar', rest or ' '], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        screen.hub.bridge.Ir(order)


def show(screen, key='', source=None):
    """Abre el recorrido. Si viene de la tarjeta, crece desde ella."""
    shot = source.grab() if source is not None else None
    start = QRect(source.mapTo(screen, source.rect().topLeft()), source.size()) if source is not None else None
    screen.page('descubre')
    view = screen.pages['descubre']
    view.show_tab(key if key in BY_KEY else view.key or next((c[0] for c in CHAPTERS if c[0] not in seen()), 'primeros'))
    screen.mark_rail()
    if shot is not None and start.width() > 40:
        Crece(screen, view, shot, start)


class Crece(QWidget):
    """La tarjeta se abre hasta ser la página."""

    def __init__(self, screen, view, shot, start):
        super().__init__(screen)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.shot, self.start, self.view, self.k = shot, start, view, 0.0
        self.setGeometry(screen.rect())
        self.show()
        self.raise_()
        self.move_ = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=280, easingCurve=QEasingCurve(QEasingCurve.Type.OutCubic))
        self.move_.valueChanged.connect(self.step)
        self.move_.finished.connect(self.deleteLater)
        self.move_.start()

    def step(self, k):
        self.k = k
        self.update()

    def paintEvent(self, _event):
        end = QRectF(QRect(self.view.mapTo(self.parentWidget(), self.view.rect().topLeft()), self.view.size()))
        a, k = QRectF(self.start), self.k
        box = QRectF(a.x() + (end.x() - a.x()) * k, a.y() + (end.y() - a.y()) * k, a.width() + (end.width() - a.width()) * k, a.height() + (end.height() - a.height()) * k)
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.setOpacity(1 - k)
        path = QPainterPath()
        path.addRoundedRect(box, 15, 15)
        p.setClipPath(path)
        p.drawPixmap(box, self.shot, QRectF(self.shot.rect()))


class Tarjeta(QFrame):
    """En Tu día, a lo ancho de «Ahora mismo» y «Lo que viene». Toda ella se pulsa."""

    def __init__(self, screen):
        super().__init__()
        self.screen, self.compact, self.pix, self.at = screen, screen.compact, {}, None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setMouseTracking(True)
        self.setAccessibleName('Descubre Ágora')
        self.setAccessibleDescription('Cómo funciona todo, con imágenes. Pulsa para ampliarlo.')
        self.setFixedHeight(104 if self.compact else 150)

    def spots(self):
        """Los capítulos que caben, cada uno con su captura."""
        high = self.height() - 24
        wide = high * 1.35
        left = 210 if self.compact else 290
        count = max(0, int((self.width() - left - 12) // (wide + 10)))
        rows = sorted((c for c in CHAPTERS if c[0] != KEYS), key=lambda c: c[0] in self.known)[:count]
        gap = (self.width() - left - 14 - count * wide) / max(1, count - 1) if count > 1 else 0
        return [(c, QRectF(left + k * (wide + min(gap, 16)), 12, wide, high)) for k, c in enumerate(rows)]

    def showEvent(self, event):
        self.known = seen()
        super().showEvent(event)

    known = frozenset()

    def mouseMoveEvent(self, event):
        at = next((c[0] for c, box in self.spots() if box.contains(event.position())), None)
        if at != self.at:
            self.at = at
            self.update()

    def leaveEvent(self, _event):
        self.at = None
        self.update()

    def enterEvent(self, _event):
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            show(self.screen, self.at or '', self)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            show(self.screen, '', self)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        plate(p, QRectF(self.rect()).adjusted(.7, .7, -.7, -.7), '#ee4f9b', 17, .8, self.underMouse() or self.hasFocus())
        left, small = 16, self.compact
        p.setPen(ink())
        p.setFont(ciudad.font(16 if small else 20, 700))
        p.drawText(QRectF(left, 13 if small else 18, 270, 28), Qt.AlignmentFlag.AlignVCenter, 'Descubre Ágora')
        p.setPen(soft())
        p.setFont(ciudad.font(11.5 if small else 13, 450))
        left_to_see = sum(c[0] not in self.known for c in CHAPTERS)
        p.drawText(QRectF(left, 42 if small else 50, 180 if small else 250, 52), Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignTop,
                   'Cómo funciona todo, con imágenes. ' + (f'Te quedan {left_to_see} capítulos.' if 1 < left_to_see < len(CHAPTERS) else 'Te queda un capítulo.' if left_to_see == 1 else 'Toca para empezar.' if left_to_see else 'Vuelve cuando quieras.'))
        for c, box in self.spots():
            hot, path = self.at == c[0], QPainterPath()
            path.addRoundedRect(box, 10, 10)
            p.save()
            p.setClipPath(path)
            ratio = self.devicePixelRatioF()
            size = QSize(round(box.width() * ratio), round(box.height() * ratio))
            if (c[0], size.width()) not in self.pix:
                whole = picture(c[0])
                self.pix[c[0], size.width()] = whole if whole.isNull() else whole.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            pix = self.pix[c[0], size.width()]
            if pix.isNull():
                plate(p, box, c[3], 3, 1.0)
                p.drawPixmap(QPointF(box.center().x() - 13, box.top() + 14), ciudad.pixmap(c[2], 26, ratio))
            else:
                p.drawPixmap(box, pix, QRectF((pix.width() - size.width()) / 2, 0, size.width(), size.height()))
            foot = QRectF(box.x(), box.bottom() - 24, box.width(), 24)
            p.fillRect(foot, QColor(6, 26, 36, 215))
            p.setPen(QColor('#f2fbff'))
            p.setFont(ciudad.font(10.5 if small else 11.5, 650))
            p.drawText(foot.adjusted(7, 0, -7, 0), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(c[1], Qt.TextElideMode.ElideRight, int(foot.width() - 14)))
            p.restore()
            color = QColor(c[3])
            color.setAlpha(255 if hot else 150)
            p.setPen(color)
            p.drawPath(path)


class Captura(QWidget):
    """La imagen del capítulo. Un clic la pone a todo lo que da la página."""

    def __init__(self):
        super().__init__()
        self.pix, self.big = QPixmap(), False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName('Captura del capítulo')
        self.setToolTip('Pulsa para verla más grande')
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def put(self, pix):
        self.pix, self.big = pix, False
        self.setVisible(not pix.isNull())
        self.fit()

    def fit(self):
        if not self.pix.isNull():
            full = round(self.width() * self.pix.height() / self.pix.width())
            self.setFixedHeight(max(80, full if self.big else min(full, 300 if self.window().height() < 900 else 430)))
            self.update()

    def resizeEvent(self, _event):
        self.fit()

    def mouseReleaseEvent(self, _event):
        self.big = not self.big
        self.setToolTip('Pulsa para hacerla pequeña' if self.big else 'Pulsa para verla más grande')
        self.fit()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        k = min(self.width() / self.pix.width(), self.height() / self.pix.height())
        w, h = self.pix.width() * k, self.pix.height() * k
        box, path = QRectF(1, 1, w - 2, h - 2), QPainterPath()
        path.addRoundedRect(box, 14, 14)
        p.save()
        p.setClipPath(path)
        p.drawPixmap(box, self.pix, QRectF(self.pix.rect()))
        p.restore()
        p.setPen(QColor(255, 255, 255, 120))
        p.drawPath(path)


class Paso(QFrame):
    def __init__(self, view, title, how, order, color, seed, tag=''):
        super().__init__()
        self.color, self.seed = color, seed
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(15, 10, 12, 11)
        lay.setSpacing(12)
        words = QVBoxLayout()
        words.setSpacing(2)
        head = label(title)
        head.setStyleSheet('font-weight:650;font-size:14px;')
        words.addWidget(head)
        words.addWidget(label(how, 'muted'))
        if tag:
            words.addWidget(label('En «' + tag + '»', 'muted'))
        words.addStretch()
        lay.addLayout(words, 1)
        if order:
            b = button('Probarlo' if order.startswith(('util:', 'lupa:')) else 'Llévame', lambda: go(view.screen, order))
            b.setAccessibleName(b.text() + ': ' + title)
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignVCenter)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        plate(p, QRectF(self.rect()).adjusted(.7, .7, -.7, -.7), self.color, self.seed, .55)


class Descubre(QWidget):
    def __init__(self, screen):
        super().__init__()
        self.screen, self.key, self.across = screen, '', 0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        top = QHBoxLayout()
        self.name = label('', 'habitatGreeting', False)
        top.addWidget(self.name, 1)
        self.find = QLineEdit()
        self.find.setPlaceholderText('¿Qué quieres saber hacer?')
        self.find.setAccessibleName('Buscar en Descubre Ágora')
        self.find.setClearButtonEnabled(True)
        self.find.setMaximumWidth(330)
        self.find.textChanged.connect(self.search)
        top.addWidget(self.find, 1)
        lay.addLayout(top)
        self.about = label('')
        lay.addWidget(self.about)
        self.area, self.box = column((0, 2, 8, 6), 10)
        lay.addWidget(self.area, 1)
        self.shot = Captura()
        self.box.addWidget(self.shot)
        self.holder = QWidget()
        self.grid = QGridLayout(self.holder)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(9)
        self.box.addWidget(self.holder)
        self.box.addStretch()
        foot = QHBoxLayout()
        self.before, self.after = button('Anterior', lambda: self.step(-1)), button('Siguiente', lambda: self.step(1), True)
        foot.addWidget(button('La guía completa', lambda: screen.page('guide'), tip='Todo por escrito, con cada detalle'))
        foot.addStretch()
        foot.addWidget(self.before)
        foot.addWidget(self.after)
        lay.addLayout(foot)

    def leaf(self):
        return self.key

    def showEvent(self, event):
        super().showEvent(event)
        if not self.key:                                 # se ha llegado sin decir el capítulo: el primero que falte
            self.show_tab(next((c[0] for c in CHAPTERS if c[0] not in seen()), 'primeros'))

    def show_tab(self, key):
        if key not in BY_KEY:
            return
        self.key = key
        if self.find.text():
            self.find.blockSignals(True)
            self.find.clear()
            self.find.blockSignals(False)
        settings().setValue('vistos', sorted(seen() | {key}))
        _, name, _icon, _color, about, _steps = BY_KEY[key]
        self.name.setText(name)
        self.about.setText(about)
        self.shot.put(picture(key))
        k = [c[0] for c in CHAPTERS].index(key)
        self.before.setVisible(k > 0)
        self.after.setText(f'Siguiente: {CHAPTERS[k + 1][1]}' if k + 1 < len(CHAPTERS) else 'Volver a tu día')
        self.fill()
        self.area.verticalScrollBar().setValue(0)

    def step(self, by):
        keys = [c[0] for c in CHAPTERS]
        k = keys.index(self.key) + by
        if k >= len(keys):
            return self.screen.page('control')
        self.show_tab(keys[max(0, k)])
        return self.screen.mark_rail()

    def search(self, text):
        if not text.strip():
            return self.show_tab(self.key)
        self.shot.hide()
        self.name.setText('Cómo se hace')
        found = self.found(text)
        self.about.setText(f'{len(found)} cosas sobre eso.' if len(found) > 1 else 'Una cosa sobre eso.' if found else 'Aquí no sale. Prueba con otra palabra, o pregúntaselo a Ágora en Conversación.')
        self.fill(found)
        return None

    @staticmethod
    def found(text):
        want, out = words_of(text), []
        for c in CHAPTERS:
            for row in c[5]:
                first, rest = norm(row[0]).split(), norm(c[1] + ' ' + row[1]).split()
                got = [3 if any(w in n for n in first) else 1 if any(w in n or len(w) > 4 and near(w, n.strip('.,:;«»')) for n in rest) else 0 for w in want]
                if want and all(got):
                    out.append((sum(got), row, c))
        return [(r, c) for _n, r, c in sorted(out, key=lambda x: -x[0])[:14]]

    def fill(self, rows=None):
        while self.grid.count():
            old = self.grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        found = rows is not None
        chapter = BY_KEY[self.key]
        rows = rows if found else [(r, chapter) for r in chapter[5]]
        self.across = self.fits()
        for k, ((title, how, order), c) in enumerate(rows):
            self.grid.addWidget(Paso(self, title, how, order, c[3], k * 5 + 2, c[1] if found else ''), k // self.across, k % self.across)
        for c in range(3):
            self.grid.setColumnStretch(c, 1 if c < self.across else 0)

    def fits(self):
        return max(1, min(3 if self.key == KEYS else 2, self.width() // (300 if self.key == KEYS else 400)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.key and self.fits() != self.across:
            self.fill(self.found(self.find.text()) if self.find.text().strip() else None)

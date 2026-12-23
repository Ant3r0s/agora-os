# Nimbo · tu PC, a mano

## Inicio para cualquiera

**Centro** sitúa el logo animado de Nimbo en el centro, con la respuesta breve y el campo para hablar o escribir debajo. **Conversación ↗** continúa el mismo hilo en la vista amplia de tablas, gráficas, esquemas e imágenes compatibles con el visor. El lateral **Tu PC** reúne Aplicaciones, Archivos, Ajustes, Espacios, Terminal, Encargos, Telegram y Sesión; **Tu día** agrupa Conexiones y Agenda. Los accesos a aplicaciones habituales quedan sobre el campo de texto. La animación se detiene cuando el logo no está visible o activas Ahorro. La franja inferior conserva Wi-Fi, Bluetooth, sonido, multimedia, avisos, batería, reloj y apagado. El engranaje abre **Control del PC**, con los ajustes instalados de KDE, búsqueda y favoritos. «Todos los ajustes de KDE» abre las preferencias completas.

- **Meta (Windows):** aplicaciones.
- **Meta + Espacio:** volver al Centro.
- **Meta + K:** buscar aplicaciones, ajustes, proyectos, ventanas y acciones.
- **Meta + L:** bloquear manualmente.

## Aplicaciones y pantallas

Las aplicaciones son programas reales, gestionados por KWin en el área de Nimbo. Cada pantalla dispone de cuatro espacios. Puedes cambiar de pestaña, mover una ventana a otro espacio o pantalla, verla a pantalla completa o sacarla de Nimbo desde el menú de su pestaña. Con HDMI hay un centro por monitor; al retirarlo todo se adapta al portátil. La pantalla preferida queda guardada para recuperarla al reconectar.

Si una ventana no reaparece después de reposo, usa **Espacios → Recuperar vista**. En portátil está en **⋯ → Recuperar vista sin cerrar**. Reajusta la presentación sin cerrar procesos ni recargar páginas. Un programa que realmente se haya cerrado no puede recuperarse como si siguiera vivo.

## Motor: Codex, Hermes y OpenRouter

El motor habitual es **Codex con tu cuenta de ChatGPT**, por el app-server oficial. No necesita guardar aquí una API key de OpenAI. Su disponibilidad y límites son los de tu cuenta; necesita conexión a Internet. El modelo efectivo aparece en los eventos de los encargos. El cliente termina al acabar la conversación o el encargo correspondiente.

**OpenRouter** sigue siendo una alternativa seleccionable desde Motor. Se conservan las rutas gratuitas y el límite de precio cero. No hay un modelo de conversación local residente ni opciones 2B/4B.

**Conversación** permite texto, voz, tablas Markdown, gráficas y esquemas. Conserva el hilo durante la sesión. «Nueva conversación» lo limpia. Las respuestas breves se pueden ver en Centro, en el mismo monitor desde el que escribes; «Continuar en Conversación» amplía el espacio. Las gráficas y esquemas se pueden guardar como SVG y las tablas copiar como CSV desde el menú contextual. Los visuales no ejecutan el código del modelo.

## Encargos y aplicaciones con Hermes

En **Centro → Encargos**, escribe el objetivo y elige:

- **Proyecto / encargo largo:** crear o continuar una carpeta de Proyectos, generar varios archivos, ejecutar pruebas y reparar errores.
- **Control de aplicaciones:** leer ventanas y controles con computer-use-linux, actuar y verificar los resultados. La sesión debe estar desbloqueada. Las aplicaciones que no expongan controles accesibles pueden necesitar una captura y el portal de KDE.

Ejemplos: «Crea un inventario con varios archivos, datos simulados y pruebas; ejecútalo y corrige fallos» o «Abre Chrome, busca jazz en YouTube y reproduce el primer vídeo». Las órdenes reconocidas de los agentes existentes siguen disponibles.

**Enviar y ver actividad** abre el seguimiento. También puedes pedir «encargo largo: …» o «controla pantalla: …». Conversación puede poner en marcha un encargo cuando la petición necesita herramientas. Puedes seguir hablando mientras Hermes trabaja. Actividad muestra pasos reales y sus roles; cada robot representa una función, no otro modelo residente.

Los proyectos quedan en **~/Documents/Taller/Proyectos/**. En Encargos puedes seleccionar uno para continuar, abrir su carpeta o detener su ejecución. Las escrituras de la herramienta de proyecto conservan versiones anteriores en `.nimbo/versiones/`. El contexto del proyecto se guarda en `.nimbo/sesion.json` para iterarlo; esto es independiente del chat temporal.

Hermes tiene un límite de 1.400 MiB, 20 pasos, 24 solicitudes y 20 minutos; una tarea pesada a la vez. El cliente Codex es otro proceso temporal. La memoria mostrada como pico observado del ejecutor corresponde a Hermes y sus procesos de herramientas, no al resto del PC. Las pruebas de código se ejecutan sin red, con el proyecto escribible, HOME oculto y sistema de solo lectura. Se usan intérpretes/compiladores presentes; no se instalan dependencias del sistema automáticamente.

## Telegram: vincular tu bot

1. En Telegram abre **@BotFather**, envía `/newbot` y sigue sus indicaciones para crear tu bot.
2. En Nimbo abre **Centro → Telegram** (o Encargos → Telegram).
3. Pega el token del bot en el campo oculto y pulsa **Vincular bot**. Se guarda en el llavero; no lo pegues en chats ni documentos.
4. Abre tu bot y envía el mensaje `/vincular …` que muestra Nimbo. El código caduca en cinco minutos.
5. Vuelve a Nimbo, comprueba el nombre/ID de tu cuenta y pulsa **Autorizar esta cuenta y activar**.

A partir de ahí el puente solo acepta tu cuenta y chat privado. Ignora grupos y otros remitentes. Se inicia con tu sesión hasta que pulses **Desconectar Telegram**. El PC tiene que estar encendido y conectado; no puede recibir encargos mientras esté suspendido.

Comandos: `/hermes objetivo`, `/pantalla objetivo`, `/estado`, `/tarea 12`, `/cancelar ID`, `/trabajo`, `/presentacion`, `/ahorro`, `/restaurar`, `/bloquear` y `/ayuda`. También acepta las órdenes de los agentes, como «abre Chrome» o «estado del wifi». Esta primera integración admite texto; los mensajes de voz de Telegram aún no se transcriben.

## Voz y permisos

«Oye Nimbo» y sus variantes se detectan en local. Hablar inicia la escucha; Silencio detiene la conversación. Se conservan los componentes ligeros de reconocimiento de voz y los timbres de Piper; no son los GGUF de conversación retirados. La conversación y visión de Codex usan la nube solo después de pedirlas.

En **Rutinas y permisos → Permisos de Nimbo** puedes habilitar o bloquear micrófono, pantalla, nube, encargos y archivos. Al quitar el micrófono se detienen oído/voz; al activarlo vuelve la invocación. Los pasos de los encargos y las herramientas vuelven a comprobar los permisos. «Último acceso» indica una comprobación autorizada, sin guardar contenido.

Estos controles afectan a Nimbo, no convierten Linux en un aislamiento universal. No deshacen efectos anteriores ni detienen necesariamente un programa ya lanzado. Para parar una tarea usa su botón **Detener**; para detener agentes/voz en conjunto usa **Parada de IA**. Memoria/RAM muestra los encargos activos y permite detenerlos; no borra documentos ni vacía cachés del sistema.

## Rutinas y bloqueo

**Trabajo:** equilibrado y brillo 80 %. **Presentación:** brillo 90 %, ciudad tranquila y protección frente a reposo automático. **Ahorro:** brillo 55 %, menos animación y menos sondeos de fondo. **Restaurar estado anterior** recupera los ajustes previos y respeta cambios hechos después a mano. No cierran aplicaciones ni cambian resolución.

Tu preferencia general es **no bloquear ni suspender por inactividad**. El apagado del panel por ahorro puede seguir siendo independiente del bloqueo. Cerrar la tapa y **Windows + L** bloquean; se mantiene el bloqueo al reanudar. Las acciones de emergencia de batería crítica se conservan.

## Diagnóstico y límites

Control del PC permite abrir audio, red, pantallas, accesibilidad, usuarios, energía, actualizaciones, copias, servicios de inicio y el resto de ajustes disponibles. Un módulo instalado no implica hardware compatible o una función ya configurada. Las acciones administrativas siguen usando los permisos y diálogos de KDE.

Nimbo usa una interfaz Qt nativa y una ciudad dibujada sin un modelo por robot. La integración no promete controlar todas las aplicaciones ni reparar un proceso que haya fallado internamente; cuando no puede verificar algo debe indicarlo en Actividad. Los errores de herramientas y pruebas se conservan como tales, no como éxitos simulados.

## Cuotas de Codex y núcleo reactivo

Encima del logo, Centro muestra el porcentaje disponible y el próximo restablecimiento de las ventanas que devuelve Codex. En esta cuenta son una ventana de 5 horas y una semanal, no un cupo diario. Se consultan al iniciar, cada cinco minutos y al pulsar ↻; los avisos recibidos durante el uso de Codex también actualizan la caché. Los valores corresponden a la cuenta, no exclusivamente a Nimbo, y no equivalen a un número de mensajes restante. Las horas se muestran en la zona horaria del PC. Si la consulta falla se conservan los datos anteriores, marcados como tales; al pasar el restablecimiento no se inventa un 100 %, se espera a la siguiente consulta.

El logo mantiene un movimiento suave en reposo, un pulso al escuchar y una rotación más rápida mientras espera la respuesta. Al hablar Nimbo, el halo y las ondas siguen la amplitud real de su voz local, enviada desde la reproducción de audio. El pulso de escucha indica el estado del micrófono, no mide la intensidad de tu voz. La animación se detiene si no está visible o activas Ahorro.

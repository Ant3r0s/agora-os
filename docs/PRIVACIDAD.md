# Qué sale de tu equipo

Ágora no tiene servidor propio, ni cuentas, ni telemetría. Lo que hace se queda en tu carpeta personal. Esto es lo que sí habla con el exterior.

| Cuándo | Con quién | Qué recibe |
| --- | --- | --- |
| Pides algo a Claude o a ChatGPT | Anthropic u OpenAI, con tu cuenta | Lo que escribes, los archivos que adjuntas y, con «Contigo» encendido, la ventana que tienes delante |
| Pides algo a la IA local | Nadie | Nada |
| Traduces entre español e inglés, buscas por lo que recuerdas o Ágora lee en voz alta | Nadie | Nada. Lo hacen motores que están en tu equipo |
| Descargas esos motores | Mozilla y Hugging Face | Qué archivo pides |
| Un agente usa su taller aparte | Las webs que abra | Lo normal de un navegador vacío, sin tus cuentas |
| El estado de la red, en Sistema | Cloudflare (`1.1.1.1`) | Un `ping` para medir cuánto tarda |
| El tiempo | Open-Meteo | Las coordenadas de la ciudad elegida. De fábrica es Madrid: cámbiala en El Tiempo |
| Correo | Tu proveedor, por IMAP y SMTP | Lo mismo que con cualquier programa de correo |
| Música en línea | YouTube, Audius, Openverse, Internet Archive, LRCLIB | Lo que buscas y lo que suena |
| Navegador | Las webs que visitas, y EasyList para el bloqueador | Lo normal de un navegador |
| Tienda y actualizaciones | Los repositorios de tu sistema y Flathub | Qué paquetes pides |
| Telegram y Conexiones | Los servicios que tú enlaces | Lo que les mandes |

Telegram, el correo, las conexiones y la voz están apagados hasta que los configuras.

## En tu red

- **El mando en el móvil** y **la paloma** funcionan por tu wifi. Cada petición va firmada y sirve una sola vez, pero el contenido viaja **sin cifrar**. Úsalos solo en una red de confianza. No están abiertos si no los enciendes.
- **Compartir cerca** se anuncia en tu red mientras tiene la ventana abierta.

## Dónde guarda las cosas

- `~/.config/nimbo`: tus ajustes.
- `~/.local/state/nimbo`: memoria, historial y conversaciones.
- Las contraseñas, en la cartera de tu sistema (Secret Service): las del correo, los calendarios, las conexiones y Telegram.

- `~/.local/share/nimbo/sentido.db`: el índice para buscar por lo que recuerdas. Solo existe si descargas ese motor, y entonces empieza a leer tus documentos, notas y correos. No lee lo que por su nombre guarda claves. Se apaga y se borra en la lámina «Sin internet».

## El taller aparte de los agentes

Es otro escritorio, con una carpeta personal vacía cada vez. No ve tus archivos, tus cuentas, tus contraseñas ni tu micrófono, y no puede abrir direcciones de tu red. Sí tiene internet. Para traer un archivo tuyo, o para enviar, comprar o borrar, te pregunta.

## Cámara, micrófono y pantalla

- La cámara no se enciende sola y se apaga al bloquear. Una luz verde en la isla avisa siempre que un programa la usa; naranja, si es el micrófono.
- La memoria visual, el oído y el bloqueo por Bluetooth son opcionales y vienen apagados.
- Los agentes piden permiso antes de enviar, borrar o ejecutar algo delicado. Lo que puede hacer cada uno se cambia en **Permisos**.

¿Has encontrado un fallo de seguridad? Mira [SECURITY.md](../SECURITY.md).

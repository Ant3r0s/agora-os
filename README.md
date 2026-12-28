<p align="center"><img src="docs/imagenes/logo.svg" width="112" alt="Á de vidrio de Ágora OS"></p>
<h1 align="center">Ágora OS</h1>
<p align="center"><b>Un escritorio de vidrio para Linux, con una ciudad de agentes dentro.</b></p>
<p align="center">
  <a href="#pruébala-en-una-ventana">Probarla</a> ·
  <a href="docs/INSTALAR.md">Instalarla</a> ·
  <a href="escritorio/GUIA.md">Guía</a> ·
  <a href="docs/ARQUITECTURA.md">Cómo está hecha</a> ·
  <a href="README.en.md">English</a>
</p>
<p align="center">
  <a href="https://github.com/Ant3r0s/agora-os/actions/workflows/pruebas.yml"><img src="https://github.com/Ant3r0s/agora-os/actions/workflows/pruebas.yml/badge.svg" alt="Estado de las pruebas"></a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/imagenes/portada-noche.webp">
  <img src="docs/imagenes/portada-dia.webp" alt="Ágora en dos pantallas: una sierra de vidrio en el portátil y el mar con la cola de una ballena en el monitor">
</picture>

Ágora sustituye el escritorio de KDE Plasma por uno propio: la barra, los avisos, el buscador, el bloqueo y 25 programas, todo del mismo vidrio. Detrás hay una ciudad donde cada edificio es un especialista al que le puedes encargar algo, con Claude, con ChatGPT o con una IA que no sale de tu equipo.

El fondo cambia con la hora. Si lees esto con GitHub en oscuro, arriba es de noche.

## Pruébala en una ventana

No instala nada ni ve tus archivos. Necesitas Plasma 6 en Wayland.

```bash
git clone https://github.com/Ant3r0s/agora-os
cd agora-os
./instalar.py --revisar   # te dice si falta algún paquete
./probar.sh
```

¿Te la quedas? `./instalar.py` la pone en tu carpeta personal, sin contraseña de administrador, y `./instalar.py --quitar` lo deja todo como estaba. [Los detalles](docs/INSTALAR.md).

## Demo

<a href="docs/RECORRIDO.md"><img src="docs/imagenes/recorrido.webp" width="100%" alt="Recorrido por nueve escenas de Ágora"></a>

Hay más en [el recorrido](docs/RECORRIDO.md): la isla, la música, el monitor y los gestos.

## La ciudad

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/imagenes/ciudad-noche.webp">
  <img src="docs/imagenes/ciudad-dia.webp" alt="La ciudad vista desde arriba, con 24 edificios de vidrio de colores y dos globos que llegan">
</picture>

Veinticuatro edificios, cada uno con su oficio. Tocas el Banco y le das una factura; tocas la Fábrica y le pides un programa. Cuando varios trabajan juntos, se ven los hilos entre ellos.

- **Los globos** son los agentes que abres por tu cuenta, en su aplicación o en una terminal. Van al edificio donde trabajan y levantan la mano si te esperan.
- **De noche, la ciudad sueña.** Repasa lo que sabe de ti, encuentra lo repetido y lo que no cuadra, y por la mañana te lo propone. No cambia nada sin tu sí.
- **Tiene vecinos.** Pasean por la barra, comentan la canción que suena y te acercan el archivo que acabas de guardar.

## Las ventanas se funden

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/imagenes/juntas-noche.webp">
  <img src="docs/imagenes/juntas-dia.webp" alt="El Editor y Archivos juntos: sus marcos de vidrio se unen y en la costura se lee «Que Claude compare las dos»">
</picture>

Acercas dos ventanas y sus bordes se unen. En la costura sale una gota: entre dos programas, una IA los compara; entre un programa y una IA, se pone a trabajar en él. **Pedir**, en cada cabecera, trae a quien elijas, que ya ve lo que tienes delante.

<table>
  <tr>
    <td width="50%"><img src="docs/imagenes/zonas.webp" alt="Cuatro programas repartidos en la pantalla"><br><b>Zonas.</b> <code>Meta + Z</code> reparte hasta seis ventanas a la vez, también las minimizadas.</td>
    <td width="50%"><img src="docs/imagenes/tienda.webp" alt="La Tienda con programas para empezar"><br><b>Tienda.</b> Enseña cómo quedará cada programa en vidrio antes de instalarlo.</td>
  </tr>
  <tr>
    <td><img src="docs/imagenes/tudia.webp" alt="Tu día, con las 24 horas pintadas como una vidriera"><br><b>Tu día.</b> Las 24 horas con su cielo, tus citas y lo que está en marcha.</td>
    <td><img src="docs/imagenes/suenos.webp" alt="La lámina de los sueños junto a la ciudad"><br><b>Los sueños.</b> «Trabajo en Madrid», «Trabajo en Valencia»: ¿con cuál te quedas?</td>
  </tr>
</table>

## Los agentes, en su propio taller

<img src="docs/imagenes/taller.webp" alt="La ciudad con una miniatura sobre la Biblioteca: un agente lee una web en su escritorio invisible, y al lado su lámina con el botón Parar">

Dile a un agente «hazlo en tu taller» y abre programas y webs en un escritorio invisible, sin mover tu ratón. Lo ves en pequeño sobre su edificio y lo cortas con **Parar**. No ve tus archivos ni tus cuentas; para llevarse algo tuyo, pregunta.

## Sin internet

- **Encuentra por lo que recuerdas.** «Aquel papel del seguro del coche» da con `scan_0043`, aunque no se llame así.
- **Traduce** entre español e inglés en la gota, en la lupa de pantalla, en Correo y en los subtítulos en directo.
- **Lee con voz natural**, Lola o Rafael.

Los tres motores ocupan unos 310 MB, se descargan desde Ágora si los quieres y se quitan igual de fácil.

## Lo que trae

| | |
| --- | --- |
| **Para el día** | Hoy, Agenda, Notas, Contactos, Correo, Mensajes, Reloj, Tiempo, Calculadora |
| **Para tus cosas** | Archivos, Visor, Editor, Fotos, Música, Pizarra, Capturas, Emojis |
| **Para el equipo** | Ajustes, Monitor, Discos, Tienda, Llaves, Terminal, Navegador, Compartir cerca |
| **La isla** | Avisos, buscador, música y lo que está en marcha, en una cápsula que crece y se recoge |
| **Dos pantallas** | Dos escritorios distintos. La que no usas se despeja, y con una película se apaga |
| **Sin manos** | Gestos con la cámara, voz, y el móvil como mando |

El vidrio también se tiñe con la carátula de lo que suena. Está todo en la [guía](escritorio/GUIA.md).

<table>
  <tr>
    <td width="50%"><img src="docs/imagenes/fotos-musica.webp" alt="Fotos por meses y Música"><br><b>Fotos y Música.</b> Las tuyas, con búsqueda por fecha, lugar o el texto que sale en ellas.</td>
    <td width="50%"><img src="docs/imagenes/monitor.webp" alt="El Monitor, con un edificio por programa"><br><b>Monitor.</b> Cada programa es un edificio: cuanta más memoria usa, más alto.</td>
  </tr>
</table>

## Unas teclas

| | | | |
| --- | --- | --- | --- |
| `Meta` | Aplicaciones | `Meta + K` | Buscar o hacer algo |
| `Meta + Z` | Zonas | `Meta + Mayús + L` | Rodear algo y convertirlo en lo que es |
| `F12` | La terminal que baja | `Meta + Mayús + I` | La IA ve lo que tienes delante |
| `Meta + R` | Grabar una zona | `Meta + Mayús + Esc` | **Apartar Ágora si algo se atasca** |

## Tuya de verdad

- **Sin cuentas, sin servidor y sin telemetría.** [Qué sale de tu equipo y cuándo](docs/PRIVACIDAD.md).
- **Pregunta antes.** Los agentes piden permiso para enviar, borrar o ejecutar algo delicado.
- **Con red.** Si una versión no arranca, vuelve sola a la última que funcionaba. Si Ágora se cae, sale el escritorio de KDE.
- **La cámara no se enciende sola**, y una luz en la isla avisa cuando algo la usa.

## Antes de instalarla

Ágora la hizo una persona para su portátil y la usa a diario. Eso tiene un lado bueno y otro malo:

- Solo se ha probado en Arch y derivadas, con Plasma 6.8 y una gráfica AMD. La Tienda y las actualizaciones necesitan `pacman`.
- La instalación se ha ensayado en carpetas vacías, no todavía en otros equipos. **Pruébala antes en una ventana.**
- No es una distribución ni un compositor: KWin sigue llevando las ventanas, el bloqueo y la contraseña de administrador.
- Está solo en español.
- La IA local es lenta sin gráfica dedicada. Claude y ChatGPT van con tu propia cuenta y gastan tu cuota.

## Por dentro

Más de 110.000 líneas de Python, con PyQt6 y GTK, y [542 pruebas](agentes/pruebas) que se pasan en un escritorio invisible. Todo el camino está en el historial, desde el primer día.

Si quieres echar una mano, empieza por [CONTRIBUTING.md](CONTRIBUTING.md). Para un fallo de seguridad, [SECURITY.md](SECURITY.md).

[Licencia MIT](LICENSE) · [Lo que es de otras personas](TERCEROS.md)

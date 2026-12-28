# Cómo está hecha

Ágora no es una distribución ni un compositor. Es un escritorio que se pone encima de KWin: KDE sigue llevando las ventanas, las teclas y la seguridad; todo lo que ves y tocas es de Ágora.

```mermaid
flowchart TB
  subgraph pantalla[Lo que ves]
    centro["<b>Centro</b><br/>ciudad, barra, láminas<br/><i>PyQt6</i>"]
    isla["<b>Isla</b><br/>avisos, lupa, música<br/><i>GTK + layer-shell</i>"]
    vecinos["<b>Habitantes</b><br/><i>GTK + layer-shell</i>"]
    apps["<b>Programas</b><br/>Archivos, Correo, Editor…<br/><i>uno por proceso</i>"]
  end
  subgraph detras[Lo que hay detrás]
    agentes["<b>Servicio de agentes</b><br/>permisos, tareas, memoria"]
    guardian["<b>Guardián</b><br/>vuelve a la última versión buena"]
  end
  subgraph motores[Con quién piensa]
    claude[Claude Code]
    codex[Codex]
    local["IA local<br/>llama.cpp"]
  end
  kwin["<b>KWin</b> · ventanas, bloqueo, Alt+Tab"]
  centro <-->|D-Bus| isla
  centro <-->|D-Bus| apps
  centro <-->|guiones| kwin
  vecinos <-->|guiones| kwin
  centro <--> agentes
  agentes --> claude & codex & local
  guardian -.vigila.-> centro & agentes
```

## Las carpetas

| Aquí | Al instalar, en `~/.local/share` | Qué es |
| --- | --- | --- |
| [`escritorio/`](../escritorio) | `nimbo-centro` | Lo que se ve: la ciudad, la barra, la isla y los programas |
| [`agentes/`](../agentes) | `taller` | Motores de IA, habitantes, voz, Telegram, memoria y las pruebas |
| [`servicio/`](../servicio) | `taller-agentes` | El proceso que recibe los encargos y los reparte |
| [`piezas/`](../piezas) | varias | Servicios de systemd, accesos, lanzadores y piezas pequeñas |
| [`laboratorio/`](../laboratorio) | no se instala | Un escritorio invisible para probar Ágora sin tocar el tuyo |

**Por qué los nombres no coinciden.** Ágora se llamó primero Taller y luego Nimbo. Los servicios, los nombres de D-Bus (`org.nimbo.*`) y las carpetas conservan esos nombres, porque cambiarlos rompería las instalaciones que ya existen.

## Por dónde empezar a leer

| Quieres entender… | Abre |
| --- | --- |
| El arranque y las ventanas de cada pantalla | [`centro.py`](../escritorio/centro.py) |
| El vidrio: refracción, bordes que se funden, luz | [`vitral.py`](../escritorio/vitral.py) |
| La ciudad y sus edificios | [`vitral_ciudad.py`](../escritorio/vitral_ciudad.py), [`vitral_vida.py`](../escritorio/vitral_vida.py) |
| Los iconos de vidrio | [`vitral_iconos.py`](../escritorio/vitral_iconos.py), [`vitral_marcas.py`](../escritorio/vitral_marcas.py) |
| Cómo se colocan las ventanas de otros programas | [`espacios.py`](../escritorio/espacios.py), [`espacios.js`](../escritorio/espacios.js) |
| La isla | [`isla.py`](../escritorio/isla.py) |
| Un programa completo y pequeño | [`calculadora.py`](../escritorio/calculadora.py), sobre la base común [`casa.py`](../escritorio/casa.py) |
| Permisos de los agentes | [`nimbo_permisos.py`](../agentes/nimbo_permisos.py), [`nimbo_agente.py`](../agentes/nimbo_agente.py) |
| La IA local | [`ia_local.py`](../escritorio/ia_local.py) |
| La red de seguridad | [`guardian.py`](../agentes/guardian.py) |

Los programas suelen ir en dos archivos: `correo.py` es la ventana y `correo_motor.py`, lo que hace. El motor se prueba sin pantalla.

## Qué se deja en manos de KDE

- **KWin**: componer, colocar y cerrar ventanas, y Alt + Tab (con dibujo propio).
- **La contraseña de administrador** y **quien comprueba la del bloqueo**. Ágora pinta la pantalla de bloqueo, pero nunca ve tu contraseña.
- **Red, Bluetooth, sonido y energía**: Ágora habla con NetworkManager, BlueZ, PipeWire y PowerDevil.

Si Ágora se cae y no vuelve en 40 segundos, sale el escritorio de KDE para que sigas trabajando. `Meta + Mayús + Esc` la aparta a mano.

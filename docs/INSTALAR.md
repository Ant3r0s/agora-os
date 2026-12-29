# Instalar, actualizar y quitar

## Qué necesitas

- **KDE Plasma 6 en Wayland.** Se ha hecho y se usa a diario sobre Plasma 6.8.
- **Python 3.12** o más nuevo.
- Una gráfica con OpenGL. Sin ella funciona con `AGORA_SIN_GL=1`, con un vidrio más sencillo.
- Unos 2 GB de memoria libre. La IA local pide 2,2 GB libres mientras contesta.

`./instalar.py --revisar` lo comprueba y te dice qué paquetes faltan, sin cambiar nada. En Arch y derivadas, lo imprescindible es:

```bash
sudo pacman -S --needed python-pyqt6 python-pyqt6-webengine qt6-svg qt6-tools python-gobject python-cairo python-pillow python-numpy python-psutil python-requests python-dbus python-dateutil python-beautifulsoup4 python-cryptography python-pygments python-wcwidth gtk3 gtk-layer-shell vte3 libsecret wl-clipboard libnotify
```

En otras distribuciones los paquetes se llaman de otra forma. Ágora solo se ha probado en Arch y derivadas: la Tienda y las actualizaciones usan `pacman`, y fuera de ahí no funcionarán.

## Probarla sin instalar

```bash
./probar.sh
```

Abre Ágora en una ventana, con una carpeta personal vacía, sin internet y sin acceso a la tuya. `Control derecho` captura el teclado, para que la tecla Windows le llegue a ella. Se acaba al cerrar la ventana y `./probar.sh --borrar` limpia lo que dejó.

Dentro no funcionan el sonido, el Bluetooth, la IA ni lo que dependa de systemd.

## Instalarla

```bash
./instalar.py
```

Va todo a tu carpeta personal, sin contraseña de administrador:

1. Copia el código a `~/.local/share` y los servicios a `~/.config/systemd/user`.
2. La arranca. **Si no arranca, se para ahí** y KDE sigue como estaba.
3. Pone sus programas para abrir carpetas, fotos y textos, y se queda con las teclas.
4. Retira el panel de KDE, que vuelve solo si Ágora falla.

Antes de cambiar algo tuyo guarda cómo estaba.

## Actualizarla

```bash
git pull
./instalar.py --actualizar
```

Si has tocado el código instalado, se para y te lo dice en vez de pisarlo. Si la versión nueva no arranca, la red de seguridad vuelve a la última que funcionó.

## Quitarla

```bash
./instalar.py --quitar
```

Vuelve el panel de KDE con sus teclas y sus programas. Tus ajustes y tu memoria se quedan en `~/.config/nimbo` y `~/.local/state/nimbo`; bórralos tú si no piensas volver.

## Lo que es aparte

| Quieres… | Instala |
| --- | --- |
| Pensar con Claude | [Claude Code](https://claude.com/claude-code), y entra con tu cuenta |
| Pensar con ChatGPT | [Codex](https://github.com/openai/codex), y entra con tu cuenta |
| IA sin internet | `llama.cpp`, que da `llama-server`, y los modelos de abajo |
| Música | `mpv` y `yt-dlp` |
| Leer el texto de una imagen | `tesseract`, con los datos de español |
| Tu móvil | `kdeconnect` y `qrencode` |
| Grabar la pantalla | `gstreamer`, `gst-plugins-base` y `gst-plugin-pipewire` |
| Gestos con la mano | `mediapipe` y OpenCV para Python |
| La pantalla de entrada de vidrio | Un tema de SDDM ya instalado con el nombre `agoraia`, y `sudo bash escritorio/sddm/instalar.sh` |
| El taller aparte de los agentes | `bubblewrap` |
| Traducir sin internet | `nodejs` y `zstd`. El motor, 50 MB, se descarga en la lámina «Sin internet» |
| Buscar por lo que recuerdas | `llama-server`, de llama.cpp. El motor, 121 MB, se descarga en la misma lámina |
| Que Ágora hable | `python -m venv ~/.local/share/neon-jarvis/venv` y, con el `pip` de esa carpeta, `piper-tts`. La voz natural usa el mismo entorno; sus 138 MB se descargan en la lámina «Sin internet» |

### Los modelos de la IA local

En la lámina «Sin internet» se descarga el que recomendamos: [Nemotron 3.5 Bolt E2B](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E2B-2GB), de NVIDIA (4,1 GB en disco). Pide 2,2 GB de memoria libre: más de la mitad del archivo se consulta a trozos y puede quedarse en el disco.

Si no está, Ágora usa estos, si los pones en `~/.local/share/nimbo/modelos` con estos nombres exactos:

- **Con poca memoria** (1,1 GB): `qwen2.5-1.5b-instruct-q4_k_m.gguf`, de [Qwen/Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF). Entiende bastante peor.
- **Para los sueños de la ciudad** (2,7 GB), opcional: `Qwen3.5-4B-Q4_K_M.gguf`, de [unsloth/Qwen3.5-4B-GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF). De noche busca recuerdos que no cuadran.

## Si algo va mal

- **Se queda atascada:** `Meta + Mayús + Esc` la aparta.
- **No arranca:** `journalctl --user -u nimbo-centro -n 50`.
- **Va lenta:** arráncala con `AGORA_SIN_GL=1`.

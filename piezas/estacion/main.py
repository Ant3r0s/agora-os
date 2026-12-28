#!/usr/bin/env python3
import argparse
import fcntl
import hashlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME = Path.home()
BIN = HOME / ".local/bin"
ROOT = HOME / ".local/share/taller-estacion"
STUDIO = HOME / "Documents/NEON Studio"
INBOX = STUDIO / "Entrada"
OUTBOX = STUDIO / "Resultados"
STATE = HOME / ".local/state/neon-station"
SCRIPT = ROOT / "main.py"
VOICE_MODEL = HOME / ".local/share/neon-jarvis/models/ggml-small.bin"
OCR_OPTIONS = ["--tessdata-dir", str(ROOT / "tessdata"), "-l", "spa+eng"]
IMAGE = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"}
AUDIO = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".mp4", ".webm"}
CONTEXT = {
    "1": ("⚡  DIAGNÓSTICO", "status"),
    "2": ("⌕  DUCKDUCKGO", "search"),
    "3": ("›_  TERMINAL CODE", "terminal"),
    "4": ("♫  AJUSTES DE AUDIO", "sound"),
}


def run(command, *, timeout=60, **kwargs):
    return subprocess.run(command, timeout=timeout, check=True, **kwargs)


def launch(*command):
    subprocess.Popen(command, start_new_session=True, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)


def notify(message):
    launch("notify-send", "-a", "Mesa de Nimbo", "-i", "taller-estacion", "Mesa de Nimbo", message)


def clipboard(text):
    run(["wl-copy", "--type", "text/plain;charset=utf-8"], input=text, text=True, timeout=5)


def ocr(path):
    result = run(["tesseract", str(path), "stdout", *OCR_OPTIONS], capture_output=True, text=True)
    if not result.stdout.strip():
        raise ValueError("No encontré texto legible en la imagen.")
    return result.stdout.strip()


def capture():
    with tempfile.TemporaryDirectory(prefix="neon-capture-") as directory:
        image = Path(directory) / "region.png"
        subprocess.run(["spectacle", "--background", "--region", "--nonotify",
                        "--output", str(image)], timeout=120)
        if image.is_file():
            text = ocr(image)
            clipboard(text)
            notify("Texto de la pantalla copiado.")


def transcribe(source, directory):
    wav = Path(directory) / "voice.wav"
    run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(source),
         "-t", "600", "-ar", "16000", "-ac", "1", str(wav)], timeout=90)
    result = run([str(BIN / "whisper-cli"), "-m", str(VOICE_MODEL), "-f", str(wav),
                  "-l", "es", "-t", "4", "-nt", "-np"], capture_output=True, text=True, timeout=300)
    if not result.stdout.strip():
        raise ValueError("Whisper no detectó voz.")
    return result.stdout.strip()


def searchable_pdf(source, destination, temporary):
    info = run(["/usr/bin/pdfinfo", str(source)], capture_output=True, text=True).stdout
    pages = next(int(line.split(":", 1)[1]) for line in info.splitlines() if line.startswith("Pages:"))
    if not 1 <= pages <= 25:
        raise ValueError("El OCR por lote admite PDFs de 1 a 25 páginas.")
    outputs = []
    for page in range(1, pages + 1):
        image = temporary / "page"
        run(["/usr/bin/pdftoppm", "-f", str(page), "-l", str(page), "-r", "160",
             "-png", "-singlefile", str(source), str(image)])
        output = temporary / f"ocr-{page:02d}"
        run(["tesseract", str(image.with_suffix(".png")), str(output), *OCR_OPTIONS,
             "/usr/share/tessdata/configs/pdf"])
        outputs.append(str(output.with_suffix(".pdf")))
    run(["/usr/bin/pdfunite", *outputs, str(destination)])


def process_file(source):
    suffix = source.suffix.lower()
    if source.stat().st_size > 250 * 1024**2:
        raise ValueError("El archivo supera el límite de 250 MiB.")
    # Each run gets its own directory, so an earlier output can always be recovered.
    with tempfile.TemporaryDirectory(prefix="neon-job-") as directory:
        temporary = Path(directory)
        if suffix == ".pdf":
            result = temporary / "buscable.pdf"
            searchable_pdf(source, result, temporary)
        else:
            result = temporary / "texto.txt"
            if suffix in IMAGE:
                body = ocr(source)
            elif suffix in AUDIO:
                body = transcribe(source, temporary)
            else:
                raise ValueError("Formato no compatible.")
            result.write_text(body + "\n", encoding="utf-8")
        base = OUTBOX / time.strftime("%Y-%m-%d")
        base.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix=source.stem[:48] + "-", dir=base))
        target = folder / result.name
        with result.open("rb") as data, target.open("xb") as output:
            shutil.copyfileobj(data, output)
        return target


def inbox():
    INBOX.mkdir(parents=True, exist_ok=True)
    receipts = STATE / "receipts"
    receipts.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (receipts / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return process_inbox(receipts)


def process_inbox(receipts):
    errors = 0
    for source in sorted(INBOX.iterdir()):
        if source.is_symlink() or not source.is_file() or source.suffix.lower() not in IMAGE | AUDIO | {".pdf"}:
            continue
        try:
            info = source.stat()
            identity = f"{source.name}\0{info.st_mtime_ns}\0{info.st_size}"
            receipt = receipts / hashlib.sha256(identity.encode()).hexdigest()
            if receipt.exists():
                continue
            target = process_file(source)
            receipt.write_text(str(target), encoding="utf-8")
            print(target, flush=True)
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            print(f"{source.name}: {error}", file=sys.stderr)
            errors += 1
    return bool(errors)


def gui(mode):
    from PyQt6.QtCore import QProcess, QTimer, Qt
    from PyQt6.QtWidgets import QApplication, QDialog, QGridLayout, QLabel, QPushButton, QVBoxLayout

    app = QApplication(sys.argv[:1])
    app.setDesktopFileName("taller-estacion")
    app.setStyleSheet("""
        QDialog { background: #ffffff; border: 2px solid #597887; }
        QLabel { color: #18344a; font: bold 15px monospace; }
        QPushButton { color: #095872; background: #f1f8fb; border: 1px solid #597887;
                      padding: 14px; border-radius: 12px; font: bold 12px monospace; }
        QPushButton:hover { background: #e4f1f6; border-color: #597887; color: #095872; }
    """)
    dialog = QDialog()
    dialog.setWindowTitle("Mesa de Nimbo")
    dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)

    if mode == "radar":
        grid = QGridLayout(dialog)
        grid.setContentsMargins(26, 22, 26, 22)
        grid.setSpacing(12)
        title = QLabel("◈  MESA DEL TALLER")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(title, 1, 1)
        try:
            workspace = run(["qdbus6", "org.kde.KWin", "/KWin", "org.kde.KWin.currentDesktop"],
                            timeout=1, capture_output=True, text=True).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            workspace = ""
        context_label, context_mode = CONTEXT.get(workspace, CONTEXT["1"])
        actions = [
            (0, 0, "▧  Agentes", ("agents",)),
            (0, 1, "◉  LEER PANTALLA", ("capture",)),
            (0, 2, context_label, (context_mode,)),
            (1, 0, "♫  DICTAR", ("dictate",)),
            (1, 2, "▤  BANDEJA", ("folders",)),
            (2, 0, "▦  CONSOLA", ("forge",)),
            (2, 1, "◇  FLUJOS", ("workflows",)),
            (2, 2, "◎  BUSCAR WEB", ("search",)),
        ]
        def action(args):
            launch(sys.executable, str(SCRIPT), *args)
            dialog.accept()
        for row, col, label, args in actions:
            button = QPushButton(label)
            button.clicked.connect(lambda _, cmd=args: action(cmd))
            grid.addWidget(button, row, col)
        dialog.show()
        return app.exec()

    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(26, 22, 26, 22)
    status = QLabel("● DICTADO LOCAL · HABLA AHORA")
    stop = QPushButton("■ TERMINAR Y COPIAR")
    layout.addWidget(status)
    layout.addWidget(stop)
    with tempfile.TemporaryDirectory(prefix="neon-dictate-") as directory:
        file = Path(directory) / "capture.wav"
        record = subprocess.Popen(["pw-record", "--rate", "16000", "--channels", "1",
                                   "--format", "s16", str(file)])
        job = QProcess(dialog)
        timer = QTimer(dialog)
        timer.setSingleShot(True)

        def finish():
            timer.stop()
            stop.setEnabled(False)
            status.setText("◌ TRANSCRIBIENDO…")
            if record.poll() is None:
                record.send_signal(signal.SIGINT)
            wait_for_recording(time.monotonic() + 2)

        def wait_for_recording(deadline):
            if record.poll() is None and time.monotonic() < deadline:
                QTimer.singleShot(60, lambda: wait_for_recording(deadline))
                return
            if record.poll() is None:
                record.kill()
                record.wait()
            job.start(sys.executable, [str(SCRIPT), "copy-audio", str(file)])

        def finished(code, _):
            if code == 0:
                dialog.accept()
            else:
                status.setText("▲ NO SE PUDO TRANSCRIBIR")
                stop.setText("CERRAR")
                stop.clicked.disconnect()
                stop.clicked.connect(dialog.reject)
                stop.setEnabled(True)

        stop.clicked.connect(finish)
        timer.timeout.connect(finish)
        job.finished.connect(finished)
        timer.start(60000)
        dialog.show()
        try:
            return app.exec()
        finally:
            if record.poll() is None:
                record.terminate()
                record.wait(timeout=3)
            if job.state() != QProcess.ProcessState.NotRunning:
                job.terminate()
                job.waitForFinished(1000)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("radar", "capture", "dictate", "copy-audio", "folders",
                                         "inbox", "forge", "workflows", "agents",
                                         "status", "search", "terminal", "sound"))
    parser.add_argument("file", nargs="?")
    mode, file = vars(parser.parse_args()).values()
    if mode in ("radar", "dictate"):
        return gui(mode)
    if mode == "capture":
        capture()
    elif mode == "copy-audio":
        with tempfile.TemporaryDirectory(prefix="neon-transcribe-") as directory:
            clipboard(transcribe(Path(file), directory))
        notify("Dictado copiado. Pégalo donde quieras con Ctrl+V.")
    elif mode == "folders":
        for path in (INBOX, OUTBOX):
            path.mkdir(parents=True, exist_ok=True)
        launch("dolphin", str(STUDIO))
    elif mode == "inbox":
        return inbox()
    elif mode == "forge":
        launch("kioclient", "exec", str(HOME / ".local/share/applications/taller-consola.desktop"))
    elif mode == "workflows":
        run(["systemctl", "--user", "start", "neon-dagu.service"], timeout=8)
        launch("xdg-open", "http://127.0.0.1:17831/")
    elif mode == "agents":
        launch(str(BIN / "taller-agentes"))
    elif mode == "status":
        launch("alacritty", "--title", "Nimbo · Diagnóstico", "-e", "bash", "-c",
               '"$HOME/.local/bin/taller-consola" status | less')
    elif mode == "search":
        launch("xdg-open", "https://duckduckgo.com/")
    elif mode == "terminal":
        launch("alacritty", "--working-directory", str(HOME / "Documents/Codex"))
    elif mode == "sound":
        launch("systemsettings", "kcm_pulseaudio")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        notify("La operación no terminó. Revisa el registro del flujo.")
        raise SystemExit(1)

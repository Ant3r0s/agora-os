#!/usr/bin/env python3
"""On-demand Qt radial menu for the Ágora desktop."""
import argparse
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QFont, QIcon, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QApplication, QWidget

from mesas import context

HOME = Path.home()
DATA = HOME / ".local/share/taller"
ICONS = HOME / ".local/share/icons/hicolor/scalable/apps"
PYTHON = "/usr/bin/python"
ATTACH = ("gtk-launch", "taller-agentes.desktop")
ROOT = (
    ("Voz", "dictado", (PYTHON, str(DATA / "assistant.py"), "--listen")),
    ("Captura", "captura", "capture"),
    ("Mesas", "mesas", (PYTHON, str(DATA / "mesas.py"))),
    ("Ventana", "ventana", "window"),
    ("Audio", "audio", "sound"),
    ("Sofá", "sofa", (PYTHON, str(DATA / "workspace.py"), "scene", "sofa")),
    ("Agentes", "agentes", ATTACH),
    ("Curro", "curro", (PYTHON, str(DATA / "workspace.py"), "scene", "curro")),
)
WINDOW = tuple((name, "ventana", (str(DATA / "acciones-ventana"), *args))
    for name,args in (
        ("A la izquierda", ("izquierda",)), ("Al HDMI", ("mueve","--screen","hdmi")),
        ("A la derecha", ("derecha",)), ("Al portátil", ("mueve","--screen","portatil")),
        ("Maximizar", ("maximiza",)), ("Minimizar", ("minimiza",)),
        ("Traer aquí", ("aqui",)), ("Restaurar", ("restaura",)),
    ))
SOUND = (
    ("Pausa / seguir", "audio", ("playerctl","play-pause")),
    ("Subir volumen", "audio", ("wpctl","set-volume","--limit","1.0","@DEFAULT_AUDIO_SINK@","5%+")),
    ("Siguiente", "audio", ("playerctl","next")),
    ("Bajar volumen", "audio", ("wpctl","set-volume","@DEFAULT_AUDIO_SINK@","5%-")),
    ("Silenciar", "audio", ("wpctl","set-mute","@DEFAULT_AUDIO_SINK@","toggle")),
    ("Salidas", "audio", ("systemsettings","kcm_pulseaudio")),
)
CAPTURE = (
    ("Capturar zona", "captura", (PYTHON,str(HOME / ".local/share/nimbo-centro/capturas.py"),"zona")),
    ("Leer zona · OCR", "archivo", (PYTHON,str(HOME / ".local/share/taller-estacion/main.py"),"capture")),
)
GROUPS = {"root": ("Ágora", ROOT), "window": ("Ventana", WINDOW),
          "sound": ("Audio", SOUND), "capture": ("Captura",CAPTURE)}
COLORS = {name: QColor(value) for name,value in {
    "ivory":"#18344a","copper":"#597887","muted":"#375a70","ink":"#ffffff",
    "plate":"#f1f8fb","focus":"#e4f1f6","rule":"#c6e4ec","green":"#095872"
}.items()}


class Wheel(QWidget):
    def __init__(self, target, benchmark=False):
        super().__init__(flags=Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.resize(400,272)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setWindowTitle("Órbita · Ágora")
        self.target = target
        self.group = "root"
        self.selected = 0
        self.icons = {}
        self.benchmark = benchmark
        self.idle=QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self.close)
        self.idle.start(14000)
        self.first_paint = False
        self.icons["voz"] = QIcon(str(ICONS / "taller-voz.svg"))
        for _, items in GROUPS.values():
            for _,icon,_ in items:
                self.icons[icon] = QIcon(str(ICONS / f"taller-{icon}.svg"))

    @property
    def elements(self):
        return GROUPS[self.group][1]

    def button(self, index):
        slots = {8: (1,2,5,8,7,6,3,0), 6:(1,2,5,7,6,3), 2:(3,5)}
        slot = slots[len(self.elements)][index]
        gap = 7
        w = (self.width()-24-2*gap)/3
        h = (self.height()-46-2*gap)/3
        return QRectF(12 + (slot%3)*(w+gap), 12 + (slot//3)*(h+gap),w,h)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        disk = QRectF(1,1,self.width()-2,self.height()-2)
        painter.setPen(QPen(QColor("#99bdcd"),1))
        painter.setBrush(QColor(5,20,33,246 if self.underMouse() else 235))
        painter.drawRoundedRect(disk,16,16)
        cx,cy = self.width()/2,self.height()/2-11
        def font(size,bold=False):
            f=QFont("Noto Sans")
            f.setPixelSize(size)
            f.setBold(bold)
            painter.setFont(f)
        def label(rect,name,color):
            painter.setPen(QColor(color))
            painter.drawText(rect,Qt.AlignmentFlag.AlignCenter,name)
        for radius in (34,30):
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#95c0d0" if radius==34 else "#164e67"),1))
            painter.drawEllipse(QPointF(cx,cy),float(radius),float(radius))
        self.icons["voz"].paint(painter,int(cx-14),int(cy-24),28,28)
        font(11,True)
        label(QRectF(cx-40,cy+3,80,18),GROUPS[self.group][0],"#a8eeff")
        for index,(text,icon,_) in enumerate(self.elements):
            rect = self.button(index)
            picked = index == self.selected
            painter.setPen(QPen(QColor("#168999" if picked else "#245369"),1))
            painter.setBrush(QColor("#17485b" if picked else "#0a2335"))
            painter.drawRoundedRect(rect,11,11)
            size = 25 if self.height()<300 else 30
            self.icons[icon].paint(painter,int(rect.center().x()-size/2),int(rect.center().y()-size/2-9),size,size)
            font(10,True)
            label(QRectF(rect.x()+5,rect.y()+4,15,14),str(index+1),"#6bdced")
            font(11,True)
            label(QRectF(rect.x(),rect.center().y()+7,rect.width(),19),text,"#d4f6ff")
        font(11)
        label(QRectF(8,self.height()-30,self.width()-16,22),
              ("Órbita   ·   " if self.group=="root" else "") + "1–"+str(len(self.elements))+"   ·   Flechas y retorno   ·   Esc","#7ac1d1")
        painter.end()
        if self.benchmark and not self.first_paint:
            self.first_paint = True
            print(f"FRAME {time.monotonic_ns()}",flush=True)

    def hover_index(self,pos):
        return next((index for index in range(len(self.elements)) if self.button(index).contains(pos)),None)

    def focusOutEvent(self,event):
        super().focusOutEvent(event)
        QTimer.singleShot(170,lambda:self.close() if not self.isActiveWindow() else None)

    def mouseMoveEvent(self,event):
        self.idle.start(14000)
        index = self.hover_index(event.position())
        if index is not None and index != self.selected:
            self.selected = index
            self.update()

    def mouseReleaseEvent(self,event):
        if event.button() == Qt.MouseButton.RightButton:
            self.back()
        else:
            index = self.hover_index(event.position())
            if index is not None:
                self.activate(index)

    def back(self):
        if self.group == "root":
            self.close()
        else:
            self.group = "root"
            self.selected = 0
            self.update()

    def activate(self,index):
        options = self.elements
        action = options[index][2]
        if isinstance(action,str):
            self.group = action
            self.selected = 0
            self.update()
            return
        env = os.environ.copy()
        env["TALLER_WINDOW_ID"] = self.target
        cmd = list(action)
        if self.group == "window" and self.target:
            cmd.extend(["--window",self.target])
        try:
            subprocess.Popen(cmd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,start_new_session=True)
        except OSError as error:
            subprocess.Popen(["notify-send","-a","Ágora","Rueda",str(error)])
        self.close()

    def keyPressEvent(self,event):
        self.idle.start(14000)
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.back()
        elif key in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Space):
            self.activate(self.selected)
        elif Qt.Key.Key_1 <= key < Qt.Key.Key_1 + len(self.elements):
            self.activate(key - Qt.Key.Key_1)
        elif key in (Qt.Key.Key_Right,Qt.Key.Key_Down,Qt.Key.Key_Tab):
            self.selected = (self.selected + 1) % len(self.elements)
            self.update()
        elif key in (Qt.Key.Key_Left,Qt.Key.Key_Up,Qt.Key.Key_Backtab):
            self.selected = (self.selected - 1) % len(self.elements)
            self.update()
        else:
            super().keyPressEvent(event)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    sys.path.insert(0,str(Path.home()/'.local/share/nimbo-centro'))
    from estilo import install as nimbo_style
    nimbo_style(app)
    app.setDesktopFileName("taller-rueda")
    try:
        target = context()
    except Exception:
        target = ""
    if not target:
        target = "no-context"
    wheel = Wheel(target,args.benchmark)
    delayed = QTimer(wheel)
    delayed.setSingleShot(True)
    def anchor():
        if not wheel.isVisible() or os.environ.get("XDG_CURRENT_DESKTOP")!="KDE": return
        from workspace import kwin
        try:
            code=(DATA/"shortcut.js").read_text()
            place=code[code.index("function placeWheel"):code.index("workspace.windowAdded.connect")]
            kwin(place+"\nfor (const w of workspace.windowList()) placeWheel(w,false);")
        except Exception as exc:
            print("Rueda: no se pudo anclar",exc,file=sys.stderr)
    delayed.timeout.connect(anchor)
    def align(*_):
        screens = app.screens()
        screen = next((sc for sc in screens if sc.name().startswith("HDMI")),None) or app.primaryScreen()
        if not screen: return
        area=screen.geometry()
        compact=area.height()<870
        width=min(400,area.width()-32)
        height=272
        wheel.setScreen(screen)
        wheel.setFixedSize(width,height)
        delayed.start(320)
        wheel.move(area.x()+((area.width()-width-6)//16)*16,area.y()+min(400 if compact else 432,area.height()-height-64))
    align()
    app.screenAdded.connect(lambda *_:QTimer.singleShot(300,align))
    app.screenRemoved.connect(lambda *_:QTimer.singleShot(300,align))
    wheel.show()
    if args.benchmark:
        QTimer.singleShot(5000, wheel.close)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

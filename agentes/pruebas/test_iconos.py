"""Los iconos de vidrio: cada regla lleva a una pieza que existe, y el punto es del color de su icono."""
import os
import sys
import unittest
import xml.dom.minidom
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
AGORA = Path(os.environ.get('AGORA') or Path.home() / '.local/share/nimbo-centro')
sys.path[:0] = [str(AGORA), str(Path(__file__).resolve().parents[1])]
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
import vitral_ciudad as ciudad  # noqa: E402
import vitral_iconos as iconos  # noqa: E402
import vitral_marcas as marcas  # noqa: E402


class Piezas(unittest.TestCase):
    def test_cada_regla_tiene_su_pieza_y_se_pinta(self):
        for part, name in marcas.RULES:
            self.assertIn(name, ciudad.ICONS, part)
        for name in marcas.ICONS:
            xml.dom.minidom.parseString(ciudad.svg(name))
            image = ciudad.pixmap(name, 48).toImage()
            full = sum(image.pixelColor(x, y).alpha() > 60 for x in range(0, 48, 4) for y in range(0, 48, 4))
            self.assertGreater(full, 20, name)

    def test_cada_uno_el_suyo(self):
        for who, name in (('org.nimbo.web-web-whatsapp-com-04beb', 'm_whatsapp'), ('chatgpt', 'm_chatgpt'), ('chatgpt.desktop', 'm_chatgpt'), ('com.anthropic.Claude', 'm_claude'), ('google-chrome', 'm_chrome'), ('org.nimbo.Navegador', 'navegador'), ('org.nimbo.Reloj', 'reloj'),
                          ('io.github.ilya_zlobintsev.LACT', 'm_gpu'), ('avahi-discover', 'm_net'), ('org.kde.discover', 'm_store'), ('org.nimbo.web-mail-google-com-1', 'correo'), ('un-programa-raro', '')):
            self.assertEqual(iconos.glass(who), name, who)

    def test_el_punto_es_del_color_del_icono(self):
        for who, low, high in (('org.nimbo.web-web-whatsapp-com-04beb', 110, 165), ('firefox', 5, 40), ('org.nimbo.web-www-youtube-com-1', 345, 375), ('org.nimbo.Terminal', 120, 170), ('discord', 220, 250)):
            hue = QColor(iconos.main_color(who)).hslHue()
            self.assertTrue(low <= hue <= high or low <= hue + 360 <= high, (who, hue))
            self.assertGreater(QColor(iconos.main_color(who)).lightnessF(), .5)

    def test_uno_desconocido_se_recorta_en_vidrio(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QIcon
        pix = QPixmap(128, 128)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setBrush(QColor('#d02030'))
        p.drawEllipse(10, 10, 108, 108)
        p.end()
        out = iconos.build(QIcon(pix)).toImage().convertToFormat(QImage.Format.Format_ARGB32)
        self.assertEqual(out.pixelColor(2, 2).alpha(), 0)
        self.assertGreater(out.pixelColor(50, 50).red(), 120)
        self.assertGreater(len({out.pixelColor(x, 40).name() for x in range(30, 98)}), 2)


if __name__ == '__main__':
    unittest.main()

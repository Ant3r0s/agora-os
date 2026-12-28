"""Lo que se le puede pedir a cualquiera de las tres IA en Música, Correo, Archivos y Fotos."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(BASE / 'nimbo-centro'), str(BASE / 'taller')]
import contactos_motor  # noqa: E402
import correo_motor  # noqa: E402
import lazos  # noqa: E402
import vida_ia  # noqa: E402

GENTE = [{'nombre': 'Ana Ruiz', 'correos': ['ana@ejemplo.es'], 'telefonos': ['600'], 'empresa': '', 'notas': ''}, {'nombre': 'Susana Gil', 'correos': ['susana@ejemplo.es'], 'telefonos': [], 'empresa': '', 'notas': ''},
         {'nombre': 'Luis Pérez', 'correos': ['luis@ejemplo.es'], 'telefonos': [], 'empresa': '', 'notas': ''}, {'nombre': 'Luis Mora', 'correos': ['mora@ejemplo.es'], 'telefonos': [], 'empresa': '', 'notas': ''}]


class Unido(unittest.TestCase):
    def setUp(self):
        self.sent, self.ran = [], []
        for p in (mock.patch.object(lazos, 'orden', lambda prog, what: self.sent.append((prog, what))), mock.patch.object(lazos, '_run', self.ran.append),
                  mock.patch.object(contactos_motor, 'everyone', lambda words='': [r for r in GENTE if words.lower() in r['nombre'].lower()]), mock.patch.object(contactos_motor, 'FILE', Path(__file__)),
                  mock.patch.object(correo_motor, 'accounts', lambda: [{'correo': 'yo@ejemplo.es'}])):
            p.start()
            self.addCleanup(p.stop)

    def test_correo_por_nombre(self):
        asked = []
        said = vida_ia.run({'op': 'correo', 'para': 'ana', 'asunto': 'Hola', 'texto': 'Llego tarde'}, 'Claude', lambda: asked.append(1))
        self.assertEqual(self.sent, [('correo.py', {'escribe': {'para': 'ana@ejemplo.es', 'asunto': 'Hola', 'texto': 'Llego tarde', 'adjuntos': []}})])
        self.assertIn('sin enviar', said)
        self.assertEqual(asked, [1])

    def test_no_se_inventa_a_quien(self):
        for who in ('Luis', 'Marta', 'an'):
            with self.assertRaises(ValueError), mock.patch.object(correo_motor, 'Cuenta', side_effect=OSError):
                vida_ia.letter(who, 'a', 'b')
        self.assertEqual(self.sent, [])

    def test_adjuntos(self):
        with tempfile.TemporaryDirectory(dir=Path.home()) as d:
            good, bad = Path(d, 'plan.txt'), Path(d, '.env')
            good.write_text('x')
            bad.write_text('x')
            vida_ia.letter('b@b.es', '', '', [good])
            self.assertEqual(self.sent[0][1]['escribe']['adjuntos'], [str(good.resolve())])
            for f in (bad, '/etc/passwd', d + '/no'):
                with self.assertRaises(ValueError):
                    vida_ia.letter('b@b.es', '', 'x', [f])

    def test_ensenar_no_ejecuta(self):
        vida_ia.show(f'[archivo {__file__}]')
        self.assertEqual([str(x) for x in self.ran[0][1:]], [str(lazos.HERE / 'archivos.py'), __file__])
        for bad in ('web https://x.es', 'archivo /no/hay', 'nada', 'cosa x'):
            with self.assertRaises(ValueError):
                vida_ia.show(bad)

    def test_musica(self):
        vida_ia.run({'op': 'musica', 'accion': 'siguiente'}, '', None)
        self.assertEqual(self.sent, [('melodia.py', {'accion': 'siguiente'})])
        with self.assertRaises(ValueError):
            vida_ia.handle('borra')

    def test_lo_que_se_entiende(self):
        for ask, want in (('mándale un correo a Ana diciendo que llego tarde', 'escribe_correo'), ('Envía un email a luis@x.es', 'escribe_correo'), ('escríbele a Ana un correo para quedar', 'escribe_correo'),
                          ('manda este correo a la papelera', None), ('búscame las fotos de la playa', 'ver_fotos'), ('enséñame fotos de agosto', 'ver_fotos'), ('pon algo parecido', 'parecidas'), ('¿qué canción está sonando?', 'que_suena'), ('pon un temporizador de 10 minutos', 'reloj'), ('qué es una alarma', None),
                          ('búscame el contrato del piso', 'busca_archivo'), ('busca en internet el informe PISA', None), ('búscame Queen en música', 'pon_musica'), ('dame el teléfono de Ana', 'quien'), ('¿quién es Ana?', 'quien'),
                          ('¿quién es Cervantes?', None), ('busca correos de Ana', 'buscar_todo'), ('hazme una web', None), ('explícame qué es una hipoteca', None), ('borra las fotos de ayer', None)):
            self.assertEqual(vida_ia.pick(ask), want, ask)

    def test_segun_lo_que_hay_delante(self):
        for ask, front, want in (('búscame lo de la luna', 'Archivos', 'busca_archivo'), ('busca Queen', 'Música', 'pon_musica'), ('pon Rosalía', 'Música', 'pon_musica'), ('busca la playa', 'Fotos', 'ver_fotos'), ('busca a Ana', 'Correo', 'buscar_todo'),
                                 ('busca la fecha en este documento', 'Archivos', None), ('¿qué hay en esta carpeta?', 'Archivos', None), ('busca Queen', '', None)):
            self.assertEqual(vida_ia.pick(ask, front), want, ask)

    def test_a_quien_y_que(self):
        for ask, who in (('mándale un correo a Ana diciendo que llego tarde', 'Ana'), ('mándale a Ana Ruiz un correo', 'Ana Ruiz'), ('envía un correo a mi hermano Luis, que no voy', 'hermano Luis'), ('escribe un mail a ana@x.es sobre el piso', 'ana@x.es'),
                         ('envía un correo a Ana', 'Ana'), ('escribe un correo quejándome', '')):
            self.assertEqual(vida_ia.to_of(ask), who, ask)
        for ask, what in (('búscame las fotos de la playa', 'playa'), ('búscame el contrato del piso', 'contrato del piso'), ('busca el archivo de la luna', 'luna'), ('búscame Queen en música', 'Queen'), ('enséñame fotos de agosto', 'agosto'), ('pon a Rosalía', 'Rosalía')):
            self.assertEqual(vida_ia.seek_of(ask), what, ask)

    def test_tus_palabras(self):
        for ask, want in (('mándale un correo a Ana diciendo que llego tarde a la cena', ('Llego tarde a la cena', 'Llego tarde a la cena.')), ('envía un email a ana@x.es pidiendo presupuesto para pintar', ('Presupuesto para pintar', 'Te escribo para pedirte presupuesto para pintar.')),
                          ('escribe un correo a Ana sobre el piso: ¿sigue libre?', ('El piso', '¿sigue libre?')), ('envía un correo a Ana', ('', '')), ('escribe un correo a Ana sobre el piso', ('El piso', ''))):
            got = vida_ia.said_of(ask)
            self.assertEqual((got[0], got[1].replace('¿S', '¿s')), want, ask)


if __name__ == '__main__':
    unittest.main()

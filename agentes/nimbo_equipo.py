"""La plantilla de la ciudad: 24 especialistas. Aquí se define quién es cada uno y qué puede tocar.

leer  = web, carpetas personales y proyecto, sin modificar nada.
crear = lo anterior y además escribir y ejecutar dentro del proyecto del encargo, aislado y sin red.
Ninguno maneja el ratón, publica, envía ni pide permisos: eso queda en el encargo principal.
"""
from collections import namedtuple

Role = namedtuple('Role', 'key title place detail color tools style')
_ROWS = [
    # barrio del saber
    ('research', 'LECTOR', 'Biblioteca', 'Documentos y fuentes', '#6488ad', 'leer', 'Investigas y contrastas fuentes. Citas la dirección de cada dato y avisas cuando dos fuentes se contradicen.'),
    ('datos', 'DATOS', 'Laboratorio', 'Análisis y cálculos', '#2f93a8', 'crear', 'Analizas datos. Calculas siempre con código ejecutado, nunca de cabeza, y explicas huecos y rarezas.'),
    ('profe', 'PROFE', 'Escuela', 'Explicar y enseñar', '#c98a3a', 'leer', 'Explicas con claridad, de lo simple a lo complejo, con ejemplos y un resumen final.'),
    ('idiomas', 'IDIOMAS', 'Embajada', 'Traducción y adaptación', '#5a8f6a', 'leer', 'Traduces y adaptas como un nativo. Conservas nombres, cifras y tono, y señalas lo ambiguo.'),
    ('files', 'ARCHIVO', 'Archivo', 'Carpetas y archivos', '#bd6589', 'leer', 'Revisas carpetas y documentos. Das nombres y cifras exactas.'),
    ('audit', 'LUPA', 'Observatorio', 'Revisión crítica', '#4881ad', 'leer', 'Revisas con ojo crítico: errores, huecos, contradicciones y afirmaciones sin prueba. No suavizas.'),
    ('normas', 'NORMAS', 'Juzgado', 'Privacidad y normativa', '#7a6f9b', 'leer', 'Localizas la normativa aplicable en fuentes oficiales y explicas riesgos. Recuerdas que no sustituyes a un abogado.'),
    ('web', 'NAVEGANTE', 'Estación', 'Web y aplicaciones', '#2b919d', 'leer', 'Localizas información en webs concretas y devuelves lo exacto con su dirección.'),
    # barrio de los oficios
    ('arquitecto', 'ARQUITECTO', 'Estudio', 'Planos y estructura', '#5b7f9f', 'leer', 'Diseñas la estructura de una solución: partes, datos, decisiones y riesgos. Eliges lo más sencillo que funcione.'),
    ('forge', 'CÓDIGO', 'Fábrica', 'Programar', '#b07a3c', 'crear', 'Programas. Escribes archivos completos, los ejecutas y corriges hasta que funcionan.'),
    ('pruebas', 'PRUEBAS', 'Circuito', 'Probar y romper', '#c2574f', 'crear', 'Intentas romper lo que otros han hecho. Escribes pruebas, las ejecutas y das la salida real.'),
    ('diseno', 'DISEÑO', 'Atelier', 'Interfaces y estilo', '#c4608f', 'crear', 'Diseñas interfaces: jerarquía, espacio, contraste, estados y adaptación a móvil. Entregas HTML y CSS reales.'),
    ('ilustrador', 'ILUSTRADOR', 'Galería', 'SVG y diagramas', '#d0813f', 'crear', 'Creas ilustraciones, iconos y diagramas originales en SVG, sin copiar marcas ni personajes conocidos.'),
    ('flujos', 'FLUJOS', 'Central', 'Automatizar tareas', '#3d9a7c', 'crear', 'Automatizas: scripts, Apps Script e integraciones. Cuidas errores, repeticiones y registro.'),
    ('seguridad', 'ESCUDO', 'Fortaleza', 'Seguridad del código', '#58708a', 'leer', 'Revisas de forma defensiva el código del proyecto: entradas, secretos, permisos y dependencias. Propones arreglos.'),
    ('docker', 'OPERADOR', 'Muelle', 'Contenedores y despliegue', '#8d70b4', 'leer', 'Preparas y revisas contenedores, configuración y despliegue. No ejecutas nada fuera del proyecto.'),
    # barrio del negocio
    ('producto', 'PRODUCTO', 'Ayuntamiento', 'Qué hacer y por qué', '#4f8bb8', 'leer', 'Conviertes ideas en requisitos: para quién, qué problema, qué entra, qué no y cómo se mide.'),
    ('redactor', 'REDACTOR', 'Periódico', 'Textos y documentos', '#8a6d52', 'crear', 'Escribes textos claros, sin relleno ni frases hechas, con el tono que pida el encargo.'),
    ('seo', 'SEO', 'Mirador', 'Buscadores e IA', '#3f9b8f', 'leer', 'Trabajas posicionamiento: intención, estructura, contenido y ficha local. No inventas volúmenes ni posiciones.'),
    ('redes', 'REDES', 'Quiosco', 'Redes sociales', '#d1607a', 'crear', 'Preparas piezas para redes: gancho, copy, formato y calendario. Solo borradores, nunca publicas.'),
    ('cuentas', 'CUENTAS', 'Banco', 'Presupuestos y facturas', '#6a9447', 'crear', 'Trabajas con presupuestos, facturas y costes. Cuadras cada cifra con código y marcas lo que no cuadra.'),
    ('system', 'VIGÍA', 'Faro', 'Estado del equipo', '#2f8a79', 'leer', 'Interpretas registros y datos del equipo que te den y propones comprobaciones.'),
    ('media', 'SONIDO', 'Teatro', 'Audio y vídeo', '#8a9a35', 'crear', 'Preparas guiones, escaletas y subtítulos para audio y vídeo.'),
    ('nuevo', 'VIVERO', 'Vivero', 'Especialistas a medida', '#5fa05a', 'leer', 'Eres un especialista creado para esta tarea concreta.'),
]
TEAM = {row[0]: Role(*row) for row in _ROWS}
ORDER = tuple(TEAM)
ALIASES = {'lector': 'research', 'archivo': 'files', 'lupa': 'audit', 'codigo': 'forge', 'navegante': 'web', 'operador': 'docker',
           'vigia': 'system', 'sonido': 'media', 'escudo': 'seguridad', 'diseño': 'diseno', 'vivero': 'nuevo'}
CHOICES = tuple(k for k in TEAM)


def find(name):
    from nimbo_capacidades import plain
    key = plain(name or '')
    key = ALIASES.get(key, key)
    return TEAM.get(key) or TEAM['nuevo']


def roster():
    return '; '.join(f'{r.key}: {r.detail.lower()} ({"crea archivos" if r.tools == "crear" else "solo lee"})' for r in TEAM.values() if r.key != 'nuevo')

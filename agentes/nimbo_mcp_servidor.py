#!/usr/bin/python
"""Servidor MCP por stdio: deja que Claude Code (o Codex) maneje Nimbo desde fuera.

    claude mcp add nimbo -- /usr/bin/python ~/.local/share/taller/nimbo_mcp_servidor.py

No abre puertos. A propósito, NO ofrece responder a peticiones de permiso: eso solo lo hace la persona.
Dentro de una conversación de Nimbo (NIMBO_CONV) añade el control del escritorio, el aprendizaje y el reinicio.
"""
import base64
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import nimbo_largo
import nimbo_permisos
import nimbo_routing
from nimbo_telegram import quota, send_agent

PAGES = ['control', 'agents', 'chat', 'workspace', 'apps', 'system', 'routines', 'advanced', 'models']


def centro(method, *args):
    done = subprocess.run(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.' + method, *args],
                          capture_output=True, text=True, errors='replace', timeout=8)
    if done.returncode:
        raise RuntimeError('Centro no responde. ¿Está Nimbo abierto?')
    return done.stdout.strip()


def estado(_):
    jobs = [{k: job.get(k) for k in ('id', 'task', 'goal', 'status', 'last', 'route')} for job in nimbo_largo.list_jobs()[:6]]
    return {'motor': nimbo_routing.label(nimbo_routing.selected()), 'permisos': nimbo_permisos.policy(), 'encargos': jobs, 'consumo': quota()}


def encargo(args):
    spec = {'goal': args['objetivo'], 'mode': args.get('modo', 'proyecto'), 'project': args.get('proyecto', '')}
    return send_agent({'integration': spec, 'model': args.get('motor')})


def orden(args):
    from nimbo_capacidades import plain
    if re.search(r'\b(?:confirm|autoriz|acept)|^\W*(?:(?:oye )?nimbo\W+)?(?:si|dale|adelante|ok|vale)\b', plain(args['texto'])):
        raise ValueError('Las confirmaciones las da David desde Nimbo o Telegram, no tú.')
    return send_agent({'text': args['texto'], 'window': 'no-context'})


def ver(args):
    job = next((j for j in nimbo_largo.list_jobs() if j['id'] == args['id'] or str(j.get('task')) == args['id']), None)
    if not job:
        raise ValueError('Encargo no encontrado')
    return {k: job.get(k) for k in ('id', 'goal', 'status', 'outcome', 'evidence', 'answer', 'plan', 'agents', 'ask', 'files', 'project', 'error')}


def motor(args):
    nimbo_routing.valid(args['motor']) or (_ for _ in ()).throw(ValueError('Motor no disponible'))
    centro('Brain', args['motor'])
    return 'Motor: ' + nimbo_routing.label(args['motor'])


text = {'type': 'string'}
TOOLS = {
    'nimbo_estado': ('Motor activo, permisos, límites y encargos recientes de Nimbo.', {}, [], estado),
    'nimbo_encargo': ('Pone en marcha un encargo en Nimbo. Devuelve el número de tarea.', {
        'objetivo': text, 'modo': {'type': 'string', 'enum': ['proyecto', 'pantalla']}, 'proyecto': text,
        'motor': {'type': 'string', 'enum': ['codex', 'claude']}}, ['objetivo'], encargo),
    'nimbo_ver_encargo': ('Estado, plan, ayudantes y resultado de un encargo.', {'id': text}, ['id'], ver),
    'nimbo_cancelar': ('Detiene un encargo por su id.', {'id': text}, ['id'], lambda a: nimbo_largo.cancel(a['id'])),
    'nimbo_orden': ('Orden directa a los agentes: «estado del wifi», «abre Chrome», «parte de Nimbo».', {'texto': text}, ['texto'], orden),
    'nimbo_pagina': ('Muestra una página de Nimbo Centro.', {'pagina': {'type': 'string', 'enum': PAGES}}, ['pagina'],
                     lambda a: centro('Open', a['pagina']) or 'Abierta'),
    'nimbo_motor': ('Cambia el motor de Nimbo.', {'motor': {'type': 'string', 'enum': ['codex', 'claude']}}, ['motor'], motor),
}


# ---------- solo dentro de una conversación de Nimbo ----------
SLOT, CONV = os.environ.get('NIMBO_SLOT', ''), os.environ.get('NIMBO_CONV', '')


def person(question, detail=''):
    from nimbo_agente import ask
    value = ask(question, detail, slot=SLOT, conv=CONV)
    if value != 'si':
        raise RuntimeError(('David ha dicho que no' if value == 'no' else 'Nadie respondió') + '; NO se ha hecho. No lo repitas ni busques otra vía.')


class Hand:
    tools = None

    def need(self, text):
        person('Permiso para ' + text)

    def __call__(self, args):
        if Hand.tools is None:
            from nimbo_hermes_worker import Tools
            base = Path(tempfile.mkdtemp(prefix='nimbo-manos-'))
            Hand.tools = Tools({'project': str(base), 'frames': str(base / 'capturas'), 'folder': str(base), 'goal': ''})
            Hand.tools.gate = self
        data = Hand.tools.desktop(args)
        picture = Path(data['image_file']) if isinstance(data, dict) and data.get('image_file') else None
        if not picture:
            return data
        raw = base64.b64encode(picture.read_bytes()).decode()
        picture.unlink(missing_ok=True)
        return [{'type': 'text', 'text': json.dumps({k: v for k, v in data.items() if k != 'image_file'}, ensure_ascii=False)}, {'type': 'image', 'data': raw, 'mimeType': 'image/jpeg'}]


def aprender(args):
    import nimbo_habilidades
    from nimbo_equipo import TEAM
    key = args.get('especialista') or (SLOT if SLOT in TEAM else 'nuevo')
    nimbo_habilidades.folder(key)
    person(f"¿Guardar «{args['nombre']}» como habilidad de {TEAM[key].title}?", f"Para: {args['para']}\nFuente: {args.get('fuente') or 'sin indicar'}\n\n{args['instrucciones']}")
    return 'Guardada: ' + nimbo_habilidades.save(key, args['nombre'], args['para'], args['instrucciones'], args.get('fuente', ''))


def habilidades(args):
    from nimbo_equipo import TEAM
    from nimbo_habilidades import learned
    return {TEAM[k].title: [{x: s[x] for x in ('nombre', 'para', 'fuente')} for s in rows] for k in TEAM if (rows := learned(k))} or 'Todavía no hay habilidades aprendidas.'


def reiniciar(_):
    from nimbo_agente import LIVE
    LIVE.mkdir(mode=0o700, parents=True, exist_ok=True)
    (LIVE / 'reiniciar').touch(mode=0o600)
    return 'Nimbo se reiniciará en cuanto termines de responder. La conversación se conserva.'


number = {'type': 'integer'}
if CONV:
    TOOLS.update({
        'nimbo_escritorio': ('Maneja las aplicaciones abiertas del escritorio como lo haría una persona. Empieza por op=windows; luego state o find para leer los elementos y pulsa con '
                             'element_index. Si no hay elementos, usa screenshot y pulsa con x,y sobre esa imagen y el mismo window_id. Comprueba el resultado después de cada acción.', {
                                 'op': {'type': 'string', 'enum': ['windows', 'apps', 'state', 'find', 'screenshot', 'open', 'open_url', 'activate', 'action', 'click', 'value', 'type', 'key', 'scroll']},
                                 'app': text, 'window_id': number, 'element_index': number, 'text': text, 'action': text, 'x': number, 'y': number,
                                 'direction': {'type': 'string', 'enum': ['up', 'down', 'left', 'right']}}, ['op'], Hand()),
        'nimbo_aprender': ('Guarda una habilidad comprobada para que el especialista la recuerde siempre. La persona la revisa antes.', {
            'nombre': text, 'para': text, 'instrucciones': text, 'fuente': text, 'especialista': text}, ['nombre', 'para', 'instrucciones'], aprender),
        'nimbo_habilidades': ('Habilidades aprendidas por cada especialista.', {}, [], habilidades),
        'nimbo_reiniciar': ('Reinicia los servicios de Nimbo al terminar tu respuesta. Úsalo tras cambiar su código y pasar las pruebas.', {}, [], reiniciar),
    })


def handle(message):
    method, params = message.get('method'), message.get('params') or {}
    if method == 'initialize':
        return {'protocolVersion': params.get('protocolVersion', '2024-11-05'), 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'nimbo', 'version': '1.0'}}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': [{'name': n, 'description': d, 'inputSchema': {'type': 'object', 'properties': p, 'required': r}}
                          for n, (d, p, r, _) in TOOLS.items()]}
    if method == 'tools/call':
        try:
            with contextlib.redirect_stdout(sys.stderr):      # nada ajeno al protocolo por la salida estándar
                result = TOOLS[params['name']][3](params.get('arguments') or {})
            return {'content': result if isinstance(result, list) and result and isinstance(result[0], dict) and 'type' in result[0] else [{'type': 'text', 'text': result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=1)}]}
        except Exception as error:
            return {'content': [{'type': 'text', 'text': str(error)[:400]}], 'isError': True}
    raise LookupError(method)


def main():
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if 'id' not in message:
            continue
        try:
            reply = {'result': handle(message)}
        except LookupError:
            reply = {'error': {'code': -32601, 'message': 'Método no disponible'}}
        print(json.dumps({'jsonrpc': '2.0', 'id': message['id'], **reply}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

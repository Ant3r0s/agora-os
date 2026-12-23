#!/usr/bin/python
"""Servidor MCP por stdio: deja que Claude Code (o Codex) maneje Nimbo desde fuera.

    claude mcp add nimbo -- /usr/bin/python ~/.local/share/taller/nimbo_mcp_servidor.py

No abre puertos. A propósito, NO ofrece responder a peticiones de permiso: eso solo lo hace la persona.
"""
import json
import subprocess
import sys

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
            result = TOOLS[params['name']][3](params.get('arguments') or {})
            return {'content': [{'type': 'text', 'text': result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=1)}]}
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

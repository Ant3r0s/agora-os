#!/usr/bin/env python3
"""Imita la salida de Claude Code para probar el cliente sin cuenta ni cuota."""
import json
import os
import sys
if sys.argv[1:3] == ['auth', 'status']:
    print(json.dumps({'loggedIn': os.environ.get('FALSO') != 'fuera'})); sys.exit()
if '/usage' in sys.argv:
    print(os.environ.get('FALSO_USO', '')); sys.exit()
assert 'ANTHROPIC_API_KEY' not in os.environ, 'la clave API no debe llegar aquí'
assert sys.argv[sys.argv.index('--tools') + 1] == ''
data = json.loads(sys.stdin.readline())
kinds = [c['type'] for c in data['message']['content']]
say = lambda **k: print(json.dumps(k), flush=True)
say(type='system', subtype='init', model='claude-prueba')
if os.environ.get('FALSO') == 'fuera':
    say(type='result', subtype='success', is_error=True, result='Not logged in · Please run /login'); sys.exit(1)
say(type='rate_limit_event', rate_limit_info={'status': 'allowed', 'unifiedWindows': {
    'five_hour': {'utilization': .24, 'resetsAt': 4102444800}, 'seven_day': {'utilization': .13, 'resetsAt': 4102444800}}})
usage = {'input_tokens': 10, 'cache_read_input_tokens': 5, 'output_tokens': 7}
if '--json-schema' in sys.argv:
    out = {'content': '', 'tool_calls': [{'name': 'nimbo_files', 'arguments': '{"op":"list"}'}]}
    say(type='result', subtype='success', is_error=False, result='', structured_output=out, usage=usage)
else:
    for piece in ('Hola', ' ', ','.join(kinds)):
        say(type='stream_event', parent_tool_use_id=None, event={'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': piece}})
    say(type='result', subtype='success', is_error=False, result='Hola', usage=usage)

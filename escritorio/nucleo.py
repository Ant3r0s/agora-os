"""Estado del motor remoto. No arranca ni descarga modelos de conversación locales."""
from nimbo_codex import status
PROFILES={}
def configured():return 'codex'
def connection(check=None):raise RuntimeError('Los modelos de conversación locales se han retirado. Usa Codex u OpenRouter desde Ágora.')
def switch(profile):raise RuntimeError('Elige Codex u OpenRouter en Motor; ya no hay perfiles LLM locales.')

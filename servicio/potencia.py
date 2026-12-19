"""Revisión y ejecución aislada de ejemplos de PowerShell."""
import os,subprocess,re,sys,json,urllib.request,tempfile,uuid
from pathlib import Path
from forja import project_path
PS=Path.home()/'.local/share/nimbo/pwsh'
def run(script,ps=PS):
    identity=tempfile.NamedTemporaryFile()
    identity.write(f"nimbo:x:{os.getuid()}:{os.getgid()}:Nimbo:/tmp:/usr/bin/false\n".encode())
    identity.seek(0)
    cmd=['/usr/bin/systemd-run','--user','--pipe','--wait','--quiet','--collect','-p','MemoryMax=384M','-p','MemorySwapMax=0','-p','TasksMax=48','-p','RuntimeMaxSec=17','/usr/bin/timeout','15','/usr/bin/bwrap','--unshare-all','--die-with-parent','--new-session','--clearenv','--tmpfs','/tmp','--proc','/proc','--dev','/dev','--ro-bind','/usr','/usr','--symlink','usr/lib','/lib','--symlink','usr/lib','/lib64','--ro-bind',str(ps),'/pwsh','--ro-bind',str(script),'/app/main.ps1','--ro-bind',identity.name,'/etc/passwd','--chdir','/tmp']
    for k,v in {'PATH':'/usr/bin','HOME':'/tmp','LANG':'C.UTF-8','POWERSHELL_TELEMETRY_OPTOUT':'1','POWERSHELL_UPDATECHECK':'Off','DOTNET_PROCESSOR_COUNT':'2','TERM':'dumb'}.items():cmd+=['--setenv',k,v]
    cmd+=['--','/usr/bin/prlimit','--cpu=9','--fsize=67108864','--','/pwsh/pwsh','-NoLogo','-NoProfile','-NonInteractive','-File','/app/main.ps1']
    with tempfile.TemporaryFile() as output:
        p=subprocess.run(cmd,stdout=output,stderr=output,stdin=subprocess.DEVNULL,timeout=18)
        output.seek(0)
        return p.returncode,output.read(5000).decode(errors='replace')
def format_ps(code):
    # Propiedad escrita fuera de la subexpresión de cadena por algunos modelos.
    return re.sub(r'\$\((\([^()\n]+\)\s*\|\s*Measure-Object[^()\n]*)\)\.(Sum|Count|Average|Maximum|Minimum)(?=")',r'$((\1).\2)',code,flags=re.I)
def create(goal,progress):
    from assistant import Signals,Engine,preferred_model
    progress('Preparando un script PowerShell para revisión')
    e=Engine(Signals())
    try:
        e.load_model(preferred_model())
        req=e.request({'messages':[{'role':'system','content':'Genera solo código PowerShell 7 para Linux. Ejemplo de consola autónomo y corto. Sin Markdown, red, entrada, archivos, permisos, instalaciones ni cambios en el equipo. Cuenta con datos simulados si hace falta. Imprime valores, no objetos. Calcula propiedades en una variable antes de interpolar. Para Measure-Object usa $suma = (1..5 | Measure-Object -Sum).Sum y después Write-Output $suma.'},{'role':'user','content':goal[:650]}],'max_tokens':730,'temperature':.18})
        with urllib.request.urlopen(req,timeout=150) as r:
            reply=json.load(r)['choices'][0]
        code=re.sub(r'^\s*```\w*\s*|\s*```\s*$','',reply['message']['content']).strip()
        if not code or reply['finish_reason']=='length':raise ValueError('El script quedó incompleto.')
    finally:e.terminate(e.server)
    path=project_path('Nimbo PowerShell '+uuid.uuid4().hex[:8])
    path.mkdir(parents=True,mode=0o700)
    file=path/'main.ps1';file.write_text(format_ps(code)+'\n')
    subprocess.Popen([sys.executable,__file__,str(file)],start_new_session=True)
    return 'Guardado para revisión, sin ejecutar. '+str(file)
def view(path):
    from PyQt6.QtWidgets import QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QPlainTextEdit
    from PyQt6.QtCore import QTimer
    import concurrent.futures
    app=QApplication([])
    w=QWidget();w.resize(690,545);w.setWindowTitle('Nimbo · PowerShell')
    v=QVBoxLayout(w);v.addWidget(QLabel('Revisa el código antes de probarlo. Sin red ni acceso a tu carpeta personal.'))
    edit=QPlainTextEdit();edit.setPlainText(path.read_text());v.addWidget(edit,2)
    btn=QPushButton('Ejecutar lo que veo en aislamiento');v.addWidget(btn)
    out=QPlainTextEdit();out.setReadOnly(True);v.addWidget(out)
    pool=concurrent.futures.ThreadPoolExecutor(1)
    def start():
        btn.setEnabled(False);edit.setReadOnly(True);out.setPlainText('Ejecutando…')
        code=format_ps(edit.toPlainText())
        if code!=edit.toPlainText():
            edit.setPlainText(code);btn.setEnabled(True);edit.setReadOnly(False);out.setPlainText("He ajustado la interpolación. Revisa antes de ejecutar.");return
        def execute():
            with tempfile.TemporaryDirectory() as d:
                f=Path(d)/'script.ps1';f.write_text(code)
                return run(f)
        task=pool.submit(execute)
        def done():
            if not task.done():QTimer.singleShot(100,done);return
            try:
                status,log=task.result();out.setPlainText(f'Código de salida {status}\n'+log)
            except Exception:out.setPlainText('No se pudo completar la ejecución aislada.')
            btn.setEnabled(True);edit.setReadOnly(False)
        done()
    btn.clicked.connect(start);w.show();app.exec()
if __name__=='__main__':view(Path(sys.argv[1]))

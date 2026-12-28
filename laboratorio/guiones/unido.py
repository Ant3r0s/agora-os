import subprocess
r=subprocess.run(['python3','test_unido.py'],cwd=__import__('os').environ['HOME']+'/.local/share/taller/pruebas',capture_output=True,text=True);print(r.stderr[-5000:],r.stdout[-500:])

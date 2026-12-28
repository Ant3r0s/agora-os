import subprocess,sys,os;os.environ.update(XDG_CURRENT_DESKTOP='KDE',KDE_SESSION_VERSION='6')
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro'
for q in ('.local/state/nimbo/propios.json','.config/kdeglobals','.config/xdg-terminals.list','.config/mimeapps.list'):(H/q).unlink(missing_ok=True)
(H/'.config/kdeglobals').write_text('[General]\nTerminalApplication=alacritty\n');(H/'.config/mimeapps.list').write_text('[Default Applications]\ninode/directory=org.kde.dolphin.desktop\nimage/png=com.google.Chrome.desktop\ntext/plain=kate.desktop\n\n[Added Associations]\nimage/gif=gimp.desktop;\n')
def look():return {str(p.relative_to(H)):p.read_text() for d in ('.local/share/dbus-1','.config/systemd','.config') for p in (H/d).rglob('*') if p.is_file() and any(k in p.name for k in ('nimbo-gota','nimbo-marea','nimbo-dia','nimbo-correo','nimbo-vigila','FileManager1','Archivos','kdeglobals','xdg-term','mimeapps'))}|{p.name:1 for p in (H/'.local/share/applications').glob('org.nimbo*')}
a=look()
for w in ('--poner','--poner','--quitar'):
    r=subprocess.run([sys.executable,str(B/'propios.py'),w],capture_output=True,text=True);print(w,r.returncode,r.stdout[-900:],r.stderr[-600:],flush=True)
    if w=='--poner':
        os.system("grep -c 'nimbo' ~/.config/mimeapps.list; for m in image/png application/zip text/plain text/markdown; do echo $m $(xdg-mime query default $m); done")
        c=look();print(sorted(c));os.system('desktop-file-validate ~/.local/share/applications/org.nimbo.*.desktop; systemd-analyze --user verify ~/.config/systemd/user/nimbo-gota.service ~/.config/systemd/user/nimbo-marea.timer ~/.config/systemd/user/nimbo-dia.service ~/.config/systemd/user/nimbo-correo.timer ~/.config/systemd/user/nimbo-vigila.timer 2>&1 | grep -i nimbo | head -5')
print((H/'.config/mimeapps.list').read_text());d=look();print('igual que antes',a==d,[(k,a.get(k),d.get(k)) for k in set(a)|set(d) if a.get(k)!=d.get(k)])

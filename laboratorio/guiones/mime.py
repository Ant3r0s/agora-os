import subprocess
from pathlib import Path
H=Path.home();(H/'.config/mimeapps.list').write_text('[Default Applications]\ninode/directory=org.kde.dolphin.desktop\n')
q=lambda:subprocess.run(['xdg-mime','query','default','inode/directory'],capture_output=True,text=True).stdout.strip()
print('recién escrito',q());subprocess.run(['kbuildsycoca6'],capture_output=True);print('tras kbuildsycoca6',q())
print(sorted(p.name for p in (H/'.local/share/applications').glob('*') if 'olphin' in p.name),(H/'.local/share/applications/mimeapps.list').exists())

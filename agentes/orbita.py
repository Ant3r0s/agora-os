from rueda import GROUPS
import subprocess,sys
page,number=sys.argv[1:]
if page not in GROUPS or not number.isdigit():raise SystemExit(2)
action=GROUPS[page][1][int(number)][2]
if not isinstance(action,tuple):raise SystemExit(2)
subprocess.Popen(action,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)

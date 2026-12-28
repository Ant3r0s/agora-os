import subprocess
print(subprocess.run(['bash','-c',"kscreen-doctor output.Virtual-0.dimming.40; echo rc $?; kscreen-doctor -o | sed 's/\\x1b\\[[0-9;]*m//g' | grep -iE 'Output:|bright'; swayidle -w timeout 2 'echo quieto' resume 'echo vuelve' & sleep 4; kill %1"],capture_output=True,text=True,timeout=20))

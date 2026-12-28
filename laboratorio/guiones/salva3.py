import subprocess,time,signal
B="import sys,os,signal,time,threading\nimport gi\ngi.require_version('Gtk','3.0')\nfrom gi.repository import GLib,Gtk\n"
T={
'reloj alto, Gtk.main':"GLib.timeout_add(700,Gtk.main_quit,priority=GLib.PRIORITY_HIGH)\nGtk.main()",
'reloj alto, MainLoop':"l=GLib.MainLoop()\nGLib.timeout_add(700,l.quit,priority=GLib.PRIORITY_HIGH)\nl.run()",
'señal alta, MainLoop':"l=GLib.MainLoop()\nGLib.unix_signal_add(GLib.PRIORITY_HIGH,15,l.quit)\nl.run()",
'señal alta, MainLoop+reloj vivo':"l=GLib.MainLoop()\nGLib.unix_signal_add(GLib.PRIORITY_HIGH,15,l.quit)\nGLib.timeout_add(100,lambda:True)\nl.run()",
'señal alta, Gtk y late':"n=[0]\ndef f():\n    n[0]+=1\n    if n[0]%10==0:print('   late',n[0],flush=True)\n    return True\nGLib.timeout_add(100,f)\nGLib.unix_signal_add(GLib.PRIORITY_HIGH,15,lambda:(print('   TERM',flush=True),Gtk.main_quit())[1])\nGtk.main()",
'señal normal, muy ocupado':"def f():\n    time.sleep(.05)\n    return True\nGLib.timeout_add(10,f)\nGLib.unix_signal_add(GLib.PRIORITY_DEFAULT,15,lambda:Gtk.main_quit())\nGtk.main()",
'señal alta y salir luego':"GLib.unix_signal_add(GLib.PRIORITY_HIGH,15,lambda:GLib.idle_add(Gtk.main_quit) and False)\nGtk.main()",
'sin manejar':"Gtk.main()"}
for n,c in T.items():
    p=subprocess.Popen(['python3','-W','ignore','-c',B+c+"\nprint('   fuera',flush=True)"]);time.sleep(1.6);t=time.time()
    if 'reloj alto' not in n:p.send_signal(15)
    try:p.wait(2.5);print(n,'=> SALE',round(time.time()-t,2),p.returncode,flush=True)
    except subprocess.TimeoutExpired:
        w=open(f'/proc/{p.pid}/wchan').read();s=open(f'/proc/{p.pid}/stat').read().split()[2];print(n,'=> NO SALE',s,w,flush=True);p.kill();p.wait()

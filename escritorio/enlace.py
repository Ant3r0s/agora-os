"""Entrada local a los espacios de Ágora para navegadores y proyectos."""
import subprocess

def send(method,value):
 try:
  from PyQt6.QtWidgets import QApplication
  app=QApplication.instance()
  if app and hasattr(app,'nimbo_hub'):
   getattr(app.nimbo_hub.bridge,method)(value);return True
 except ImportError:pass
 try:
  result=subprocess.run(['qdbus6','org.nimbo.Centro','/Centro','org.nimbo.Centro.'+method,value],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=4)
  return result.returncode==0
 except Exception:return False

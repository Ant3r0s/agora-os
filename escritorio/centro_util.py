"""Lectura de lanzadores .desktop. Devuelve None si no existe, en vez de tumbar Centro."""
def app_info(appid):
 try:
  try:from gi.repository import GioUnix as G
  except ImportError:from gi.repository import Gio as G
  return G.DesktopAppInfo.new(appid)
 except (TypeError,ValueError,AttributeError):return None

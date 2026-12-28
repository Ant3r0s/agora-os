# Colaborar

Gracias por asomarte. Ágora está escrita en español, también el código que se ve: nombres de archivos, comentarios y mensajes.

## Probar un cambio

Nunca hace falta arriesgar tu escritorio.

```bash
./probar.sh                                          # Ágora en una ventana, con tu cambio
bash laboratorio/pruebas.sh                          # todas las baterías, en una casa vacía
python3 pruebas/test_instalar.py                     # el instalador
```

En [`laboratorio/`](laboratorio) está el escritorio invisible con el que se prueba lo que pinta KWin: ventanas de verdad, ratón simulado y capturas, sin que salga nada en tu pantalla.

## Al escribir

- **Todo en vidrio.** Los colores, botones y láminas salen de `vitral.py` y `vitral_piezas.py`. No metas estilos sueltos.
- **Textos cortos y sin jerga.** Di qué pasa y qué hacer. Nada de culpar a quien lo usa.
- **Lo que cambies se tiene que poder deshacer**, y lo que envía, borra o ejecuta pide permiso antes.
- **Los motores, sin pantalla.** Lo que no sea dibujar va en `algo_motor.py`, para que se pueda probar.
- **Datos inventados** en pruebas y capturas. Ni correos, ni teléfonos, ni rutas de nadie.

## Enviar

Abre primero una incidencia si el cambio es grande. En la petición cuenta qué se nota al usarlo y pon una captura si se ve. Las baterías pasan solas en cada petición.

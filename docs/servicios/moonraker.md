# Moonraker (en la impresora)

> **Tipo:** Guía práctica · **Destino:** permanente

## Qué es
La API web de Klipper. Los módulos que vigilan la impresora le preguntan por temperatura, estado y progreso.

¿No sabes si tu impresora lo tiene, o es una Bambu Lab o una Prusa? Mira [¿Funciona con mi impresora?](../impresoras.md).

## Dónde corre
**En la propia impresora**, no en la Pi ni en este repo. Este repo no lo instala: la impresora tiene que traer Klipper y Moonraker. Muchas máquinas ya vienen así (por ejemplo las que corren Fluidd o Mainsail). Si la tuya no, sigue la guía oficial de Moonraker: https://moonraker.readthedocs.io/

## Qué módulos lo usan
Los que declaran `moonraker` en `servicios` de su `modulo.json` (vigilante, historial, timelapse…).

## Cómo se instala
1. Comprueba que la impresora tiene Klipper y Moonraker (la página de Fluidd o Mainsail abre en `http://192.0.2.10`).
2. Anota su IP (aquí el ejemplo `192.0.2.10`) y ponla en la configuración del módulo que lo use.
3. Si Moonraker rechaza a la Pi, agrega la dirección de la Pi (ejemplo `192.0.2.20`) a `trusted_clients` en su `moonraker.conf` y reinícialo.

## Cómo comprobar que funciona
Desde la Pi:
```
curl -s http://192.0.2.10:7125/server/info
```
Debe responder un JSON con `"klippy_state": "ready"`.

## Cómo quitarlo
No hay nada que quitar de este repo. Para quitar Moonraker de la impresora, sigue su guía oficial.

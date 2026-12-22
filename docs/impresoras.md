# ¿Funciona con mi impresora?

> **Tipo:** Guía práctica · **Destino:** permanente

Respuesta corta: **los módulos que vigilan la impresora necesitan Klipper con Moonraker.** La marca no importa.
Lo que importa es el programa que trae la impresora por dentro. Esta página te ayuda a saber si la tuya lo tiene,
qué funciona hoy con cada tipo de impresora y qué está pensado para más adelante.

## Primero: ¿qué es Moonraker?

Tu impresora tiene un programa que la maneja, llamado *firmware*. Algunas usan **Klipper**, y Klipper trae casi
siempre a **Moonraker**: una «ventanilla» en la red de tu casa. Cualquier aparato de la red puede preguntarle por
ella cosas como «¿qué estás imprimiendo?», «¿en qué capa vas?» o «¿qué trabajos hiciste?», y recibe la respuesta.

Los módulos de este repo no reciben nada de la impresora por su cuenta: **la Pi le pregunta a Moonraker cada
cierto rato**. Si la impresora está apagada, no pasa nada malo. La Pi no encuentra a nadie y vuelve a preguntar
más tarde.

## Cómo saber si tu impresora tiene Moonraker

1. Busca la IP de tu impresora. Suele aparecer en su pantalla, en *Ajustes → Red* o *Wi‑Fi*. En los ejemplos de
   este repo es `192.0.2.10`: cámbiala por la tuya.
2. En un computador o celular conectado a la misma red, abre el navegador y escribe `http://192.0.2.10`.
3. **Si se abre una página llamada Fluidd, Mainsail o Creality Print con el estado de la impresora**, casi seguro
   tiene Moonraker.
4. Para confirmarlo, desde la Pi escribe esto en la terminal:
   ```
   curl -s http://192.0.2.10:7125/server/info
   ```
   Si ves un texto que contiene `"klippy_state": "ready"`, tiene Moonraker y está lista. Si no responde, prueba
   con el puerto `4408` en vez de `7125`, porque algunas máquinas lo usan. Si ninguno responde, revisa la guía
   [Moonraker](servicios/moonraker.md).

## Qué funciona con cada impresora

| Tu impresora | Estado hoy |
|---|---|
| **Creality K2 Combo** | ✅ **Probada.** Es la máquina donde nació el repo. Todos los módulos funcionan con ella. |
| Otras con Klipper y Moonraker (Voron, Sovol SV08, Qidi, Elegoo Neptune 4, Creality K1…) | 🟡 **Deberían funcionar, sin probar.** Hablan el mismo idioma que la K2. Si pruebas una, cuéntanos cómo te fue. |
| Bambu Lab (X1, P1, A1) | 🔴 **Todavía no.** No trae Moonraker. Hay un plan, explicado más abajo. |
| Prusa (MK4, MK3.9, XL, Mini, Core One) | 🔴 **Todavía no.** No trae Moonraker. Hay un plan, explicado más abajo. |
| Impresoras con firmware Marlin (Ender 3 y parecidas, de fábrica) | 🔴 **No.** No están conectadas a la red. Para usarlas habría que instalarles Klipper. |

En la tabla de módulos del [README](../README.md), la columna **«Solo K2»** marca los módulos que solo se han
probado con la K2. El módulo **puente-impresora** sí es exclusivo de Creality, porque usa un canal propio de la K2.

### Lo que sirve con cualquier impresora

Estos módulos no le preguntan nada a la impresora, así que funcionan con cualquier marca: **calculadora**,
**studio**, **generadores-3d**, **stock-tiendas**, **avisos** y **filtro-red**.

## Impresoras sin Moonraker: lo que está pensado

La idea es poner una **«puerta de la impresora»** en el medio. Cada módulo le hace siempre las mismas preguntas a
esa puerta (estado, capa, historial, pausar), y detrás hay un **traductor** por marca que sabe hablar con cada
impresora. Hoy existe un solo traductor, el de Moonraker. Para sumar una marca nueva, se agrega su traductor y los
módulos no cambian.

Esto es lo que se averiguó sobre otras marcas. **Nada de esto está probado con una impresora real.**

### Bambu Lab (X1, P1, A1), sin probar

- **Cómo se le habla:** por **MQTT**, un canal de mensajes que la impresora abre en la red de tu casa (puerto
  `8883`, con TLS). El usuario es `bblp` y la clave es el **código de acceso LAN** que muestra la pantalla.
- **Lo que se podría leer:** estado, progreso, capa actual y total de capas, temperaturas y tiempo restante.
- **Lo que se podría hacer:** pausar, reanudar y cancelar.
- **Cámara:** las X1 dan video por `rtsps://` en el puerto `322`. Las P1 y A1, fotos por un canal propio en el
  puerto `6000`.
- **Ojo:**
  - Desde 2025, con el firmware nuevo, Bambu pide activar el **Modo Desarrollador** para que otros programas
    puedan controlarla. Sin ese modo, probablemente solo se pueda mirar.
  - **El historial de trabajos y los gramos usados no están en la impresora: viven en la nube de Bambu.**
- Fuentes: [OpenBambuAPI](https://github.com/Doridian/OpenBambuAPI),
  [ha-bambulab](https://github.com/greghesp/ha-bambulab),
  [anuncio de Bambu sobre la autorización](https://blog.bambulab.com/firmware-update-introducing-new-authorization-control-system-2).

### Prusa (MK4, MK3.9, XL, Mini, Core One), sin probar

- **Cómo se le habla:** por **PrusaLink**, una pequeña página web dentro de la impresora (`http://` en el puerto
  `80`). El usuario es `maker` y la clave es la que configuraste en la impresora.
- **Lo que se podría leer:** estado, progreso, temperaturas, tiempo imprimiendo y tiempo restante. **La capa no.**
- **Lo que se podría hacer:** pausar, reanudar y cancelar.
- **Cámara:** solo una foto, y solo si la impresora tiene una cámara configurada.
- **Ojo:** **el historial de trabajos y los gramos usados no están en la impresora: viven en Prusa Connect, su
  nube.**
- Fuente: [especificación oficial de PrusaLink](https://github.com/prusa3d/Prusa-Link-Web/blob/master/spec/openapi.yaml).

### Lo que ninguna de las dos da sin la nube

Ninguna guarda en la impresora **el historial de trabajos ni los gramos usados**. Para tener historial, la puerta
tendría que ir anotando ella misma cada trabajo que ve empezar y terminar. Los trabajos que pasen mientras la Pi
está apagada se perderían.

## ¿Tienes una de estas impresoras y quieres ayudar?

Abre un *issue* en GitHub con la marca, el modelo y la versión del firmware. Ahí se coordina la prueba del
traductor. Mientras no esté probado, este repo no promete que funcione.

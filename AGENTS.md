# AGENTS.md

Guía para quien modifique este repo, persona o herramienta automática.

- **Se escribe para alguien de nivel básico.** Todo README, página de `docs/`, instalador y mensaje de error tiene
  que poder seguirlo alguien que nunca abrió una terminal ni configuró una Raspberry Pi. Cada paso dice qué
  teclear, dónde y qué debería ver si salió bien. Cada término técnico se explica la primera vez que aparece, y
  cada error dice qué hacer después. Si un cambio necesita conocimiento previo para usarse, no está terminado.
- **Se piensa para una instalación nueva.** Todo módulo, README e instalador parte de una máquina recién
  instalada: un servidor con Debian (o Raspberry Pi OS de 64 bits) y una impresora con Klipper y Moonraker. Nada
  puede depender de rutas, nombres o servicios que solo existen en el taller donde nació el repo. Lo que el
  usuario tiene que contestar (por ejemplo, la IP de su impresora) lo pregunta el instalador; no se le manda a
  editar archivos a mano.
- **Moonraker se avisa de frente.** Todo módulo que hable con la impresora lo dice al comienzo de su README, antes
  de los pasos: necesita una impresora con Klipper y Moonraker, cómo comprobar si la tuya lo tiene y con qué
  impresoras se sabe que funciona. Si solo se probó con un modelo, lo dice.
- **Moonraker no es la única puerta.** El código que habla con la impresora se escribe para que mañana se pueda
  agregar otra forma de hablarle (por ejemplo, una marca sin Moonraker) sin reescribir el módulo: la dirección y
  el tipo de impresora salen de la configuración, y las preguntas a la impresora pasan por un solo lugar del
  módulo. Esa otra forma no se construye hasta que alguien la necesite.

- Nada personal en el repo: ni IP reales, ni tópicos, ni llaves, ni nombres de clientes. Los ejemplos usan solo los
  valores de ejemplo: impresora `192.0.2.10`, Pi `192.0.2.20`, host `mi-pi.local`, tópico `tu-topico-secreto`.
- Toda opción nueva va a su `config.example` con un valor de ejemplo.
- `modulo.json` es el dueño de las dependencias de cada módulo. Las tablas de los README se generan, no se editan a mano.
- Antes de cada commit se corren las dos herramientas:
  - `python3 herramientas/modulos.py --check` debe imprimir `MODULOS_OK`
  - `python3 herramientas/privacidad.py --lista <lista de privacidad> ` debe imprimir `PRIVACIDAD_OK`
- El trabajo va en ramas y entra a `main` por PR con el CI en verde. Nunca se empuja a `main` directo.
- La Pi del taller solo se actualiza a una etiqueta, nunca a una rama.
- Los tests de Python se corren con `python3 -m pytest herramientas/tests -q -p no:cacheprovider`.
- Archivos nuevos: ver `docs/organizacion_de_archivos.md`.

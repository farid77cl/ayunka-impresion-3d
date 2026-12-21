# AGENTS.md

Guía para quien modifique este repo, persona o herramienta automática.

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

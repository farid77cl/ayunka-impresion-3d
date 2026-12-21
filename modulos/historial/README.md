# <img src="../../docs/imagenes/iconos/historial.svg" alt="" width="44" height="44" align="absmiddle"> historial

Manda cada hora el historial de trabajos de la impresora a un webhook, para que n8n calcule los gramos y las horas reales de cada pieza.

## Qué hace

```mermaid
flowchart LR
  mk["Moonraker<br/>server/history/list"] -- "GET cada hora" --> sh["enviar_historial.sh<br/>historial-k2.timer"]
  sh -- "POST {jobs: [...]}" --> n8["n8n<br/>webhook historial-impresora"]
  n8 --> nube[("tu Supabase<br/>historial.json y bandeja.json")]
  nube --> studio["Studio"]
```

`historial-k2.timer` dispara cada hora (con `Persistent=true`: si la Pi estaba apagada, lo hace al encender) la unidad
`historial-k2.service`, que corre `enviar_historial.sh`. El script le pide a Moonraker el historial completo
(`/server/history/list?limit=10000`) y lo envía por `POST` al webhook, como JSON:

```json
{"jobs": [
  {"filename": "pieza_ejemplo_1h30m.gcode", "status": "completed",
   "print_duration": 5400.0, "filament_used": 4200.0, "total_duration": 5700.0}
]}
```

`jobs` es la lista tal cual la entrega Moonraker (`result.jobs`), sin tocar nada. El flujo de n8n de ejemplo usa estos campos
de cada trabajo: `filename`, `status` (`completed` cuenta como impresión buena, el resto como pérdida),
`print_duration` (segundos de impresión), `filament_used` (milímetros de filamento) y `total_duration` (segundos con
calentón y enfriado). Con eso arma el resumen por pieza y la bandeja de impresiones pendientes que lee Studio.

## Qué NO hace

- No guarda nada en la Pi: ni el historial ni un registro de lo enviado. Cada hora manda todo de nuevo.
- No calcula gramos ni precios: eso lo hace el flujo de n8n, que viene como ejemplo en `n8n/`.
- No sabe hablar con Supabase: solo envía a un webhook. Si tu destino es Supabase, lo guarda el flujo de n8n.
- No controla la impresora: solo lee su historial.

## Dónde corre

En la Raspberry Pi, en la misma red que la impresora, como `historial-k2.service` (se dispara con `historial-k2.timer`).
Corre con un usuario temporal de systemd (`DynamicUser`), sin permisos sobre el resto del sistema. Los nombres de las
unidades son los de siempre: si venías con una instalación vieja, esta las reemplaza en el mismo sitio.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| nube | módulo | no | — | si el destino del webhook es tu Supabase |
| python3 | runtime | sí | ≥ 3.11 | arma el cuerpo JSON {"jobs": [...]} que se envía |
| curl | apt | sí | — | pide el historial a Moonraker y lo envía al webhook |
| n8n | servicio | sí | — | recibe el historial por webhook; el script solo envía |
| moonraker | servicio | sí | — | la impresora entrega por ahí su historial de trabajos (solo se lee) |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh historial
```

Deja el programa en `/opt/ayunka/historial`, la configuración en `/etc/ayunka/historial/historial.env` y la unidad con su
temporizador. Se puede repetir: no pisa tu `historial.env`. Con la dirección de ejemplo el timer queda sin activar; se activa
al completar `WEBHOOK` y volver a correr el instalador, o con `sudo systemctl enable --now historial-k2.timer`.

**Si vienes de la instalación vieja:** el script suelto `/home/pi/enviar_historial.sh` ya no se usa y se puede borrar. Las
unidades `historial-k2.service` y `historial-k2.timer` conservan su nombre y las reemplaza el instalador; copia a
`historial.env` los valores de `K2` y del webhook que tenía el script viejo.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh historial`, sobre una Debian 13 recién instalada):

```bash
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends curl python3
# el instalador del módulo
sudo bash modulos/historial/instalar.sh
```

Servicio externo obligatorio: [n8n](../../docs/servicios/n8n.md): recibe el historial por webhook; el script solo envía.

Servicio externo obligatorio: [moonraker](../../docs/servicios/moonraker.md): la impresora entrega por ahí su historial de trabajos (solo se lee).
<!-- instalacion:fin -->

### Importar el flujo de n8n

El ejemplo está en `n8n/workflow-historial.example.json`.

1. En n8n: **Workflows → Import from file**, y elige ese archivo.
2. En el nodo **⚙️ Configuración**, reemplaza los valores `TU_…`: `TU_SUPABASE_URL` (la dirección de tu proyecto),
   `TU_BUCKET` (el bucket donde se guarda `impresion/historial.json`) y `TU_LLAVE_DE_SERVICIO`.
3. En el nodo **🧮 Procesar**, reemplaza `TU_MOONRAKER` por la dirección de tu impresora y ajusta los precios y el consumo
   (`PAR`, `KW`) a los tuyos.
4. Activa el flujo (**Active**) y copia la dirección de producción de su webhook: es el `WEBHOOK` de `historial.env`.

La llave de ese flujo es la **llave de servicio** de Supabase: da acceso total a tu proyecto. Vive solo en tu propio n8n; nunca
la pongas en este repo, en `historial.env` ni en una captura. Las guías de n8n y de Supabase están en `docs/servicios/`.

## Configurar

Edita `sudo nano /etc/ayunka/historial/historial.env`:

```
K2=http://192.0.2.10:4408
WEBHOOK=https://tu-n8n.ejemplo/webhook/historial-impresora
```

- `K2`: la dirección de Moonraker de tu impresora.
- `WEBHOOK`: la dirección del webhook que recibe el historial. Quien la conoce puede enviarle datos: trátala como contraseña.

Las dos son obligatorias: si falta una, el script lo dice y sale con el código 2. Después de editar no hace falta reiniciar
nada: la próxima hora lee el archivo de nuevo.

## Probar que funciona

```
sudo systemctl start historial-k2.service
journalctl -u historial-k2.service -n 20
systemctl list-timers historial-k2.timer
```

Si todo va bien, el registro muestra la respuesta del webhook. Con la impresora apagada dice «Impresora apagada, nada que
enviar» y la unidad termina bien (no es un fallo de la Pi). Pruebas del módulo, con un Moonraker y un webhook falsos:
`bash modulos/historial/tests/historial.test.sh` → `HISTORIAL_TEST_OK`.

## Desinstalar

```
sudo bash modulos/historial/desinstalar.sh          # quita el timer, el servicio y el programa; deja la configuración
sudo bash modulos/historial/desinstalar.sh --todo   # borra también /etc/ayunka/historial
```

## Problemas conocidos

- «Falta WEBHOOK» o «Falta K2» y la unidad en failed: el código 2 es una configuración incompleta; completa `historial.env`.
- «No se pudo enviar al webhook»: el flujo de n8n está inactivo, la dirección está mal (ojo con la de pruebas, `/webhook-test/`,
  que solo responde una vez) o n8n respondió con error; mira su lista de ejecuciones.
- El historial es el de toda la vida de la impresora y se manda completo cada hora: con miles de trabajos el envío pesa varios
  megas. Moonraker entrega como máximo 10000.
- El timer no figura en `systemctl list-timers`: con la dirección de ejemplo no se activa; completa `WEBHOOK` y
  corre `sudo systemctl enable --now historial-k2.timer`.

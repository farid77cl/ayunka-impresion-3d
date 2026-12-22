# <img src="../../docs/imagenes/iconos/stock-tiendas.svg" alt="" width="44" height="44" align="absmiddle"> stock-tiendas

Lee una vez al día el stock y el precio del filamento en cuatro tiendas chilenas, compara el mismo filamento entre tiendas y avisa al celular cuando vuelve un color que vigilas o baja de precio.

## Qué hace

```mermaid
flowchart LR
  t["Tiendas<br/>CICLA · Imperio 3D · Maxi3D · TodoToner"] -- "una lectura al día" --> st["stock-tiendas<br/>stock-tiendas.timer, 09:00"]
  v["vigilar.json<br/>lo que quieres seguir"] --> st
  st -- "vuelve el stock o baja el precio" --> ntfy["ntfy"] --> cel["Celular"]
  st --> est[("/var/lib/stock-tiendas<br/>stock.json e historial CSV")]
  est -- "solo stock.json y vigilar.json" --> web["http://#lt;nombre o IP de tu Pi#gt;/tiendas/<br/>módulo tablero"]
  web -- "botón 🔔 Vigilar" --> api["stock-tiendas-vigilar<br/>puerto 8093, /tiendas/api/vigilar"]
  api -- "agrega o quita reglas de la página" --> v
```

Todos los días a las 09:00 (`Persistent=true`: si la Pi estaba apagada, corre al encender) el servicio `stock-tiendas` lee
las tiendas, una tras otra y con una pausa entre pedidos: CICLA y Imperio 3D por sus APIs públicas, Maxi3D por su sitemap y
la ficha de cada producto, y TodoToner por el listado de filamentos. De cada producto saca marca, tipo (PLA, PLA+, PETG…),
acabado, color, precio, stock y, si la tienda lo dice, cuándo llega. Una tienda caída no tumba a las otras: sus filas de
ayer se quedan marcadas con `desactualizado: true`.

Compara el mismo filamento (marca, tipo, acabado y color) entre tiendas, ordenado con stock primero y por precio por kilo
(los packs de 2 y los carretes de 700 g se cuentan por kilo), y los avisos dicen dónde está más barato.

**Qué avisa.** Compara con la corrida anterior y manda un aviso por ntfy cuando algo de `vigilar.json` **vuelve a tener
stock** o **baja de precio**. La primera corrida no avisa nada: no tiene con qué comparar.

**Lo que deja.** En `/var/lib/stock-tiendas/`:

- `stock.json`: el último estado.
  - `leido_en`: la fecha y hora de la lectura (UTC).
  - `errores`: las tiendas que fallaron hoy y por qué.
  - `comparacion`: el mismo filamento en dos o más tiendas.
  - `filas`: una por producto y color, con `tienda`, `marca`, `tipo`, `acabado`, `color`, `producto`, `precio_clp`,
    `precio_kg`, `stock`, `llega` y `url`. `stock` es `true` o `false`, o la cantidad cuando la tienda la da (Maxi3D);
    `llega` es la fecha en que se espera stock; una fila vieja de una tienda caída lleva `desactualizado: true`.
- `stock_historial.csv`: una fila por producto y color por día, para ver los precios en el tiempo. Se queda en esa
  carpeta y nunca se publica.

## Qué NO hace

- No compra nada ni inicia sesión en ninguna tienda: solo lee páginas y APIs públicas, una vez al día.
- No lee Mercado Libre: necesita un navegador de verdad y pesa en la Pi.
- No sabe el color exacto: las tiendas no publican el código de color, solo su nombre. Los nombres distintos entre tiendas
  («Soft Pink» y «Rosado pastel») no se juntan en la comparación.
- No trae ntfy: es un [servicio externo](../../docs/servicios/ntfy.md). Sin tópico lee y guarda igual, pero no avisa.
- No trae la página `/tiendas/`: es del módulo [tablero](../tablero/README.md); este módulo le publica los datos.

## Dónde corre

En la Raspberry Pi (o cualquier Debian con systemd) con salida a internet, como `stock-tiendas.service` (una pasada, no
queda corriendo) disparado por `stock-tiendas.timer`. Usa un usuario temporal de systemd (`DynamicUser`), que solo escribe en
su carpeta de estado `/var/lib/stock-tiendas`.

Los botones de la página los atiende otro servicio, `stock-tiendas-vigilar.service`, que sí queda corriendo (puerto 8093).
Lo corre un usuario del sistema llamado `ayunka-tiendas`, sin contraseña y sin permisos de nada más: solo puede escribir en
`/etc/ayunka/stock-tiendas`, donde vive `vigilar.json`. El instalador lo crea y lo deja encendido. Para que los botones
funcionen hace falta además el módulo [tablero](../tablero/README.md), que es quien muestra la página.

## Depende de

<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| avisos | módulo | no | — | guarda el tópico de ntfy al que se mandan los avisos; sin él lee y guarda el stock igual, pero sin avisar |
| tablero | módulo | no | — | muestra la página /tiendas/ con el stock y lo que vigilas |
| python3 | runtime | sí | ≥ 3.11 | corre stock_tiendas.py, que solo usa la biblioteca estándar |
| ntfy | servicio | no | — | recibe los avisos y los reenvía al celular (el tópico se configura con el módulo avisos) |
<!-- dependencias:fin -->

## Instalar

Desde la raíz del repo, en la Pi (con `sudo`):

```
bash instalar.sh stock-tiendas
```

Deja el código en `/opt/ayunka/stock-tiendas`, tu lista en `/etc/ayunka/stock-tiendas/vigilar.json` (se crea vacía
solo si no existe) y activa el temporizador diario. Si el tablero está instalado, también le deja el trozo de
nginx que sirve `/tiendas/` y recarga la portada; si lo instalas después, él lo recoge solo. Se puede repetir: no pisa
tu `vigilar.json`.

<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh stock-tiendas`, sobre una Debian 13 recién instalada):

```bash
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends python3
# el instalador del módulo
sudo bash modulos/stock-tiendas/instalar.sh
```

Servicio externo opcional: [ntfy](../../docs/servicios/ntfy.md): recibe los avisos y los reenvía al celular (el tópico se configura con el módulo avisos).
<!-- instalacion:fin -->

## Configurar

**Qué vigilar.** La lista parte vacía. Lo más fácil es usar los botones de la página (mira «Vigilar desde la página»).
Si prefieres escribir reglas a mano, edita `sudo nano /etc/ayunka/stock-tiendas/vigilar.json`. Se lee en cada corrida, no
hace falta reiniciar. Por ejemplo:

```json
{
  "vigilar": [
    {"nombre": "negro eSUN PLA+", "color": ["negro", "black"], "tipo": ["PLA+"], "marca": ["eSUN"]},
    {"nombre": "cualquier rosado en CICLA", "tienda": ["CICLA"], "color": ["rosad", "pink"]}
  ]
}
```

Una regla calza si **todos** sus campos calzan; dentro de un campo basta que calce uno. Se compara sin tildes ni
mayúsculas. Campos: `nombre` (lo que dice el aviso), `color`, `tipo` (exacto: `PLA`, `PLA+`, `PETG`…), `tienda` y `marca`.
Cada campo, salvo `nombre`, va entre corchetes aunque tenga un solo valor: `["negro"]`, no `"negro"`.

**El tópico de avisos.** Se busca en este orden:

1. `NTFY_TOPICO` del entorno: el servicio la recibe de `/etc/ayunka/avisos/avisos.env` (módulo
   [avisos](../avisos/README.md)); systemd lo lee antes de soltar privilegios, así el archivo puede seguir en modo 600.
2. `NTFY_TOPIC`, el nombre que usaban las versiones anteriores.
3. Ese mismo archivo, si lo puede leer quien lo corre (una prueba a mano como root).
4. Si no hay tópico, `--avisar` escribe «sin NTFY_TOPICO: no se mandó nada» y no envía nada.

`NTFY_SERVIDOR` (por defecto `https://ntfy.sh`) sigue el mismo orden.

### Vigilar desde la página

Sin editar ningún archivo: en la página `/tiendas/` cada filamento trae un botón para vigilarlo. Hace falta tener instalados
stock-tiendas y [tablero](../tablero/README.md), y la Pi encendida.

**Paso a paso**

1. En el navegador del celular o del computador (en tu red local o con Tailscale), escribe en la barra de arriba
   `http://<nombre o IP de tu Pi>/tiendas/`, por ejemplo `http://mi-pi.local/tiendas/` o `http://192.0.2.20/tiendas/`.
   Debes ver la lista de filamentos de las tiendas, cada uno con su precio y su stock.
2. Busca el filamento que quieres y toca **🔔 Vigilar**. Debe cambiar a **🔕 Dejar de vigilar** y el filamento
   queda anotado en «Lo que vigilas» (esa sección muestra los más baratos por kilo que tienen stock, así que un
   filamento sin stock puede no aparecer ahí). Que el botón haya cambiado significa que quedó guardado.
3. Para dejar de vigilarlo, toca **🔕 Dejar de vigilar**. Vuelve a verse **🔔 Vigilar**.
4. Listo, no hay nada más que hacer. **El aviso llega en la corrida de las 09:00**, no al tocar el botón: ese día,
   si ese filamento volvió a tener stock o bajó de precio, te llega un aviso por ntfy al celular, igual que los que ya
   recibes. Si quieres probarlo antes, corre `sudo systemctl start stock-tiendas` (como en «Probar que funciona»).

**Qué vigila el botón.** La misma marca, el mismo material (PLA, PETG…) y el mismo color, **en cualquier tienda y sin
importar el acabado**: «Negro Mate» y «Black» cuentan como el mismo color. Una sola vez que lo toques sirve para las cuatro
tiendas. Si el color es solo una palabra de acabado, como «Rainbow», se vigila tal cual.

**Tus reglas escritas a mano también se ven en la página.** Salen en «Lo que vigilas», cada una con su botón
**🔕 Dejar de vigilar**: tocarlo la quita de `vigilar.json`, igual que si la borraras tú. Los botones de la lista de
filamentos, en cambio, solo cambian las reglas que creó la página (llevan `"origen": "pagina"`). El máximo es 50 reglas en
total, a mano o de la página.

**Cómo comprobar que el servicio corre.** Un servicio es un programa que la Pi mantiene encendido sola; aquí, el que recibe
los toques de los botones. En la Pi (por SSH, que es entrar a la Pi desde otro equipo escribiendo comandos, o con pantalla
y teclado), escribe:

```
sudo systemctl status stock-tiendas-vigilar
```

(`systemctl` es la herramienta que prende, apaga y mira los servicios.) *Si funciona*, entre las primeras líneas aparece
`active (running)`. Para salir de esa pantalla, aprieta la tecla `q`.

#### Si algo falla

Primero mira qué dice la página, arriba de la lista o junto al botón, y busca ese texto aquí.

- **Arriba dice «Para vigilar desde aquí, instala stock-tiendas en esta Pi» y no hay botones.** La página no encontró el
  servicio de los botones: stock-tiendas no está instalado en esta Pi, o la portada no tiene su ruta. En la Pi, entra a la
  carpeta donde bajaste el repo (por ejemplo `cd ~/ayunka-impresion-3d`), escribe `sudo bash instalar.sh stock-tiendas`
  (se puede repetir sin riesgo, no pisa tu `vigilar.json`) y recarga la página con la tecla F5. Debes ver los botones.
- **Arriba dice «El servicio de vigilar no responde bien (error 502)…» y no hay botones.** El servicio se apagó o no
  arrancó. Mira el estado con `sudo systemctl status stock-tiendas-vigilar`. Si no dice `active (running)`, escribe
  `sudo systemctl restart stock-tiendas-vigilar`, espera unos segundos, vuelve a mirar el estado y recarga con F5. Si sigue
  igual, mira los últimos mensajes con `journalctl -u stock-tiendas-vigilar -n 20` (`journalctl` muestra lo que escribió
  un servicio), copia esas líneas y repórtalas en un issue del repo; o reinstala con `sudo bash instalar.sh stock-tiendas`.
- **Un filamento dice «Esta tienda no dice la marca o el color: no se puede vigilar».** La tienda publicó ese producto sin
  marca o sin color, y sin eso no se puede comparar. Vigila otro de la lista o, si lo quieres, escribe la regla a mano en
  `vigilar.json` (mira «Configurar»).
- **Un filamento dice «Esta tienda no dice el material: no se puede vigilar».** Lo mismo, pero falta el material (PLA,
  PETG…). Se arregla igual: otro filamento, o una regla a mano.
- **Al tocar un botón sale «No pude hablar con la Pi. Revisa que estés en la misma red y vuelve a intentar.»** El celular o
  el computador perdió la conexión con la Pi (otra red Wi-Fi, la Pi apagada o Tailscale desconectado). Conéctate a la red
  de tu casa o a Tailscale y vuelve a tocar.
- **Al tocar un botón sale «No pude guardar el cambio (error …)».** El servicio contestó con un problema. Revisa que esté
  activo con `sudo systemctl status stock-tiendas-vigilar` y sigue los pasos del error 502 de arriba.
- **Al tocar el botón sale «Este pedido viene de otra página y no se acepta» (es el error 403).** El servicio solo acepta
  pedidos de la página de tu propia Pi, y esta se abrió desde otro sitio. Cierra esa pestaña, escribe tú mismo
  `http://<nombre o IP de tu Pi>/tiendas/` en la barra de arriba y vuelve a tocar.
- **Sale «Ya hay 50 reglas, que es el máximo».** Quita alguna que ya no uses: en «Lo que vigilas» toca su
  **🔕 Dejar de vigilar** (sirve también para las que escribiste a mano). Después vuelve a tocar el botón.
- **Arriba dice que el archivo `/etc/ayunka/stock-tiendas/vigilar.json` no es un JSON válido** (o «debería ser un objeto»
  o «debería ser una lista»; JSON es el formato de texto con llaves y comas en que está escrita tu lista). Alguien editó el
  archivo a mano y quedó con un error; por seguridad el servicio **no lo pisa**, y mientras esté roto no hay botones.
  Ábrelo con `sudo nano /etc/ayunka/stock-tiendas/vigilar.json`, busca la coma, llave o corchete que falta o sobra, guarda
  con `Ctrl+O`, `Enter` y sal con `Ctrl+X`. Luego recarga la página con F5: deben volver los botones.
- **Arriba dice que «la regla número …» no está entre llaves o tiene un campo mal escrito.** El archivo es un JSON válido,
  pero esa regla (contando desde arriba, la primera es la 1) no tiene la forma que se espera. Ábrela con el mismo `nano` de
  arriba: cada regla va entre llaves `{ }`, y `marca`, `tipo`, `color` y `tienda` van entre corchetes, por ejemplo
  `"color": ["negro"]` y no `"color": "negro"`. Guarda, sal y recarga con F5.
- **Toqué el botón pero no me llegó ningún aviso.** Es lo normal hasta las 09:00, y ese día solo avisa si el filamento volvió
  a tener stock o bajó de precio. Si sigue sin llegar, revisa que tengas el módulo [avisos](../avisos/README.md) (mira
  «Problemas conocidos»: «sin NTFY_TOPICO»).

## Probar que funciona

```
sudo systemctl start stock-tiendas
journalctl -u stock-tiendas -n 20
```

Debe imprimir `filas: {...}` con las filas leídas de cada tienda y `errores: ninguno`. El primer día no hay avisos. Para
probar una sola tienda, sin avisar y sin tocar el estado real:

```
python3 /opt/ayunka/stock-tiendas/stock_tiendas.py --solo CICLA --salida /tmp/prueba-stock
```

Con el tablero instalado, mira `http://<nombre o IP de tu Pi>/tiendas/`.

Pruebas del módulo (sin red). Una Debian 13 no deja instalar con `pip` en el sistema, así que van en un entorno virtual. Desde la raíz del repo:

```
sudo apt-get install -y python3-venv
cd modulos/stock-tiendas
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

## Desinstalar

```
sudo bash modulos/stock-tiendas/desinstalar.sh          # quita el temporizador, el servicio y el código; deja vigilar.json y el historial
sudo bash modulos/stock-tiendas/desinstalar.sh --todo   # borra también /etc/ayunka/stock-tiendas, /var/lib/stock-tiendas y el usuario ayunka-tiendas
```

## Problemas conocidos

- Una tienda aparece en `errores`: estaba caída o cambió su página. Sus filas de ayer siguen en `stock.json` con
  `desactualizado: true`. Si pasa varios días seguidos, la tienda cambió su formato y hay que ajustar su lector.
- TodoToner corta la conexión a veces a mitad del listado: se reintenta en la corrida siguiente.
- «sin NTFY_TOPICO: no se mandó nada»: no hay tópico; instala [avisos](../avisos/README.md).
- La página `/tiendas/` sale vacía el primer día: el servicio publica `stock.json` al terminar su primera corrida
  (`sudo systemctl start stock-tiendas`).
- Los nombres de color cambian de una tienda a otra, así que la comparación entre tiendas solo junta los que se llaman
  igual (o los que el lector sabe traducir del inglés).

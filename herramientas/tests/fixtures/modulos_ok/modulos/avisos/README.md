# <img src="../../docs/imagenes/iconos/avisos.svg" alt="" width="44" height="44" align="absmiddle"> avisos

Avisos al celular por ntfy

## Qué hace

Diagrama de cómo llega un aviso al celular.

```mermaid
flowchart LR
  A[Evento] --> B[ntfy] --> C[Celular]
```

Ejemplo.

## Qué NO hace
Nada más.

## Dónde corre
En la prueba.

## Depende de
<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| ntfy | servicio | no | — | recibir avisos (costo: gratis) |
<!-- dependencias:fin -->

## Instalar
```
<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh avisos`, sobre una Debian 13 recién instalada):

```bash
# el instalador del módulo
sudo bash modulos/avisos/instalar.sh
```

Este módulo no necesita instalar nada antes.

Servicio externo opcional: [ntfy](../../docs/servicios/ntfy.md): recibir avisos.
<!-- instalacion:fin -->

## esto es código, no un encabezado
```

## Configurar
Sin configuración.

## Probar que funciona
Correr los tests.

## Desinstalar
Borrar la carpeta.

## Problemas conocidos
Ninguno.

# n8n

> **Tipo:** Guía práctica · **Destino:** permanente

## Qué es
Un programa de automatizaciones que recibe avisos por webhook y los manda a una hoja de cálculo, un correo u otro servicio.

## Dónde corre
Aparte, donde tú lo instales (otra máquina, un servidor o su servicio en la nube). Este repo no lo instala y es siempre opcional.

## Qué módulos lo usan
Los que declaran `n8n` en `servicios` de su `modulo.json` (historial).

## Cómo se instala
Sigue la guía oficial: https://docs.n8n.io/hosting/ . Después importa el workflow de ejemplo del módulo que lo use (`modulos/historial/n8n/workflow-historial.example.json`), actívalo y copia la dirección de su webhook (la forma es `https://tu-n8n.ejemplo/webhook/historial-impresora`) a la configuración del módulo.

## Cómo comprobar que funciona
```
curl -s -X POST -H "Content-Type: application/json" -d '{"prueba":true}' https://tu-n8n.ejemplo/webhook/historial-impresora
```
n8n debe mostrar la ejecución en su lista.

## Cómo quitarlo
Desactiva o borra el workflow en n8n y quita la dirección de la configuración del módulo.

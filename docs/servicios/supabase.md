# Supabase

> **Tipo:** Guía práctica · **Destino:** permanente

## Qué es
Una base de datos en la nube (Postgres) con una API. Sirve para que Studio guarde datos fuera del navegador y los comparta entre aparatos.

## Dónde corre
En la nube de Supabase, en **tu propio proyecto**. No corre en la Pi y este repo no lo instala. Hay plan gratuito.

## Qué módulos lo usan
Los que declaran `supabase` en `servicios` de su `modulo.json` (studio, nube, puente-impresora). Para studio es opcional: sin él guarda solo en el navegador; el puente-impresora sí lo necesita.

## Cómo se instala
1. Crea una cuenta y un proyecto en https://supabase.com/ (queda con una dirección como `https://tu-proyecto.supabase.co`).
2. En el editor SQL del proyecto, pega y ejecuta `modulos/nube/esquema.sql`.
3. En *Project Settings → API* copia la URL y la llave **pública** (`anon`; aquí el ejemplo `tu-llave-publica`) y ponlas en el `config.js` del módulo. Nunca pongas la llave de servicio en el navegador.

## Cómo comprobar que funciona
```
curl -s -H "apikey: tu-llave-publica" https://tu-proyecto.supabase.co/rest/v1/
```
Debe responder un JSON (no un error 401).

## Cómo quitarlo
Borra el proyecto en el panel de Supabase (*Project Settings → General → Delete project*) y el `config.js` del módulo.

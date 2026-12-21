/* Ayünka Studio · configuración del taller.
 *
 * Copia este archivo como `config.js` (al lado de index.html) y cambia los valores. Sin `config.js`
 * Studio arranca igual: la nube apagada, los datos solo en este navegador y los textos con datos de ejemplo.
 *
 * Aquí van SOLO valores públicos. El correo y la clave de la nube NUNCA se escriben aquí: se teclean
 * en Ajustes y quedan en el localStorage de cada equipo. `supabase.clave` es la llave pública
 * (la «anon», protegida por las reglas de la base), no la de servicio ni tu contraseña.
 */
window.AYUNKA_CFG = {
  espacio: 'ayunka',

  // La nube es opcional: con `supabase: null` todo se guarda solo en el navegador.
  // Para encenderla, pon la dirección y la llave pública de tu proyecto, por ejemplo:
  //   supabase: { url: 'https://tu-proyecto.supabase.co', clave: 'tu-llave-publica', bucket: 'archivos' }
  supabase: null,

  // Direcciones de los servicios del taller, en el mismo servidor que sirve Studio. Con null, esa parte
  // no consulta nada: las bobinas salen de los filamentos guardados y el estado de la impresora no se muestra.
  //   spoolman: '/api/spoolman'   (bobinas reales, desde Spoolman)
  //   tablero:  '/api/tablero'    (estado de la impresora, del módulo asistente)
  api: { spoolman: null, tablero: null },

  // Lo que sale en las cotizaciones en PDF, en el catálogo exportado y en los textos de WhatsApp.
  negocio: { nombre: 'Tu taller', usuario: '@tu.taller', telefono: '+56 9 0000 0000', lema: 'Hecho con cariño.' }
};

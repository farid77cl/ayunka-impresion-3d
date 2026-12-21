/* Ayünka Studio · service worker. Red primero: siempre intenta bajar la versión nueva y guarda una copia;
 * sin conexión responde con la copia. Los archivos se citan relativos a esta carpeta, igual en desarrollo
 * (modulos/studio/) que instalados (studio/, _comun/ y calculadora/ son hermanas). Cada vez que cambia
 * algo de esta lista o de lo que se guarda, se sube la versión de CACHE. */
const CACHE = 'ayunka-studio-v3';
const ARCHIVOS = [
  './',
  'index.html',
  'manifest.webmanifest',
  'datos/semilla.json',
  'js/app.js',
  'js/bandejas.js',
  'js/db.js',
  'js/impresora.js',
  'js/movimientos.js',
  'js/nube.js',
  'js/pdf.js',
  'js/version.js',
  'js/vistas/ajustes.js',
  'js/vistas/bandejasvista.js',
  'js/vistas/clientes.js',
  'js/vistas/cola.js',
  'js/vistas/cotizar.js',
  'js/vistas/filamentos.js',
  'js/vistas/finanzas.js',
  'js/vistas/impresoravista.js',
  'js/vistas/pedidos.js',
  'js/vistas/pendientes.js',
  'js/vistas/productos.js',
  'js/vistas/whatsapp.js',
  '../_comun/estilos.css',
  '../_comun/ui.js',
  '../_comun/icono/favicon-16.png',
  '../_comun/icono/favicon-32.png',
  '../_comun/icono/apple-touch-icon.png',
  '../_comun/icono/icon-192.png',
  '../_comun/icono/icon-512.png',
  '../calculadora/costos.js',
  '../calculadora/lector3mf.js'
];

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE)
      .then(c => Promise.all(ARCHIVOS.map(a => c.add(a).catch(() => { /* un archivo que falta no impide instalar */ }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(claves => Promise.all(claves.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.location.origin)) return;
  if (new URL(e.request.url).pathname.indexOf('/api/') !== -1) return;   // los servicios del taller van siempre en vivo
  e.respondWith(
    fetch(e.request)
      .then(r => {
        if (r && r.ok) { const copia = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copia)); }
        return r;
      })
      .catch(() => caches.match(e.request).then(c => c || Response.error()))
  );
});

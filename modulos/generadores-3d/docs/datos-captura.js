// Datos de ejemplo para la captura del README: abre la vista Plantillas con la plantilla de ejemplo, escribe un
// nombre y un teléfono inventados y deja que la página arme la pieza. La captura espera (CAPTURA_LISTA) a que
// el visor 3D haya dibujado la pieza. No hay nada guardado que sembrar.
location.hash = '#plantillas';

function escribir(id, valor) {
  var el = document.getElementById(id);
  if (!el || el.value === valor) return !!el;
  el.value = valor;
  el.dispatchEvent(new Event('input', { bubbles: true }));
  return true;
}

window.addEventListener('load', function () {
  var intentos = 0;
  var t = setInterval(function () {
    // el formulario aparece cuando se carga el catálogo y la plantilla
    if (escribir('pl-nombre', 'Luna') && escribir('pl-telefono', '+56 9 0000 0000') || ++intentos > 200) clearInterval(t);
  }, 50);
});

// El visor está listo cuando su canvas tiene píxeles de la pieza (no solo el fondo transparente).
window.CAPTURA_LISTA = function () {
  var c = document.querySelector('#pl-lienzo canvas');
  var boton = document.getElementById('pl-descargar');
  // calculado de verdad: el botón de descarga ya se habilitó (mientras calcula, está apagado)
  if (!boton || boton.disabled || document.querySelector('.pl-calc')) return false;
  if (!c || !c.width || !c.height || !window.Vistas || !document.getElementById('pl-nombre') ||
      document.getElementById('pl-nombre').value !== 'Luna') return false;
  var copia = document.createElement('canvas');
  copia.width = 64; copia.height = 64;
  var ctx = copia.getContext('2d');
  ctx.drawImage(c, 0, 0, 64, 64);
  var d = ctx.getImageData(0, 0, 64, 64).data, llenos = 0;
  for (var i = 3; i < d.length; i += 4) if (d[i] > 200) llenos++;
  return llenos > 150;
};

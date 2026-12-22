// La configuración de nginx de la portada con el nginx real en Docker: la sintaxis con los trozos de todos los
// módulos, y la guarda de los POST de /api/k2/. Se saltan con el motivo claro si no hay Docker o la imagen no baja.
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');
const { spawnSync } = require('node:child_process');

const MODULO = path.join(__dirname, '..');
const MODULOS = path.join(MODULO, '..');
const IMAGEN = 'nginx:' + JSON.parse(fs.readFileSync(path.join(MODULO, 'modulo.json'), 'utf8')).docker[0].version;

const sh = (cmd, args, opciones = {}) => spawnSync(cmd, args, { encoding: 'utf8', ...opciones });

function motivoParaSaltar() {
  if (sh('docker', ['version', '--format', '{{.Server.Version}}']).status !== 0) return 'no hay Docker (docker version falla)';
  if (sh('docker', ['image', 'inspect', IMAGEN]).status !== 0) {
    const p = sh('docker', ['pull', IMAGEN]);
    if (p.status !== 0) return `no se pudo bajar ${IMAGEN}: ${(p.stderr || '').trim().split('\n').pop()}`;
  }
  return null;
}

// Una raíz de instalación de prueba: corre el instalador real (sin tocar Docker) con K2_MOONRAKER apuntando a un puerto
// cerrado, y deja el trozo de cada módulo que lo trae.
function instalarEnTmp() {
  const raiz = fs.mkdtempSync(path.join(os.tmpdir(), 'tablero-'));
  fs.mkdirSync(path.join(raiz, 'etc/ayunka/tablero'), { recursive: true });
  fs.writeFileSync(path.join(raiz, 'etc/ayunka/tablero/tablero.env'),
    'K2_MOONRAKER=http://127.0.0.1:9\nSPOOLMAN_URL=http://host.docker.internal:7912\n');
  const r = sh('bash', [path.join(MODULO, 'instalar.sh')], { env: { ...process.env, RAIZ: raiz, SIN_DOCKER: '1', SIN_SYSTEMCTL: '1' } });
  assert.strictEqual(r.status, 0, r.stderr);
  const trozos = path.join(raiz, 'etc/ayunka/tablero.d');
  for (const m of fs.readdirSync(MODULOS)) {
    const carpeta = path.join(MODULOS, m, 'nginx');
    if (!fs.existsSync(carpeta)) continue;
    // los trozos propios del módulo (nginx/<nombre>.conf); las plantillas del tablero no se copian tal cual
    for (const f of fs.readdirSync(carpeta)) {
      if (f.endsWith('.conf') && f !== 'base.conf') fs.copyFileSync(path.join(carpeta, f), path.join(trozos, f));
    }
  }
  return raiz;
}

function argsContenedor(raiz) {
  const ruta = (p) => path.join(raiz, p);
  return ['--add-host=host.docker.internal:host-gateway',
    '-v', `${ruta('srv/portada')}:/usr/share/nginx/html:ro`,
    '-v', `${ruta('opt/ayunka/tablero/nginx')}:/etc/nginx/conf.d:ro`,
    '-v', `${ruta('etc/ayunka/tablero.d')}:/etc/nginx/ayunka.d:ro`];
}

test('nginx -t con la base y los trozos de todos los módulos: syntax is ok', (t) => {
  const motivo = motivoParaSaltar();
  if (motivo) return t.skip(motivo);
  const raiz = instalarEnTmp();
  try {
    const r = sh('docker', ['run', '--rm', ...argsContenedor(raiz), IMAGEN, 'nginx', '-t']);
    assert.match(r.stderr, /syntax is ok/, r.stderr);
    assert.strictEqual(r.status, 0, r.stderr);
    for (const m of ['asistente', 'camara', 'timelapse', 'tiendas', 'k2', 'spoolman']) {
      assert.ok(fs.existsSync(path.join(raiz, `etc/ayunka/tablero.d/${m}.conf`)), `falta el trozo ${m}`);
    }
  } finally { fs.rmSync(raiz, { recursive: true, force: true }); }
});

test('un trozo que es un server completo, en tablero.d/servidores, también carga', (t) => {
  const motivo = motivoParaSaltar();
  if (motivo) return t.skip(motivo);
  const raiz = instalarEnTmp();
  try {
    fs.writeFileSync(path.join(raiz, 'etc/ayunka/tablero.d/servidores/otro.conf'),
      'server {\n    listen 80;\n    server_name otro.ejemplo;\n    location / { return 204; }\n}\n');
    const r = sh('docker', ['run', '--rm', ...argsContenedor(raiz), IMAGEN, 'nginx', '-t']);
    assert.match(r.stderr, /syntax is ok/, r.stderr);
  } finally { fs.rmSync(raiz, { recursive: true, force: true }); }
});

function pedir(puerto, metodo, ruta, cabeceras) {
  return new Promise((ok, mal) => {
    const req = http.request({ host: '127.0.0.1', port: puerto, method: metodo, path: ruta, headers: cabeceras }, (res) => {
      res.resume();
      res.on('end', () => ok(res.statusCode));
    });
    req.on('error', mal);
    req.end();
  });
}

test('/api/k2/: el POST solo pasa con el Origin del mismo sitio; PUT no', async (t) => {
  const motivo = motivoParaSaltar();
  if (motivo) return t.skip(motivo);
  const raiz = instalarEnTmp();
  let id = '';
  try {
    const run = sh('docker', ['run', '-d', '-p', '127.0.0.1::80', ...argsContenedor(raiz), IMAGEN]);
    assert.strictEqual(run.status, 0, run.stderr);
    id = run.stdout.trim();
    const puerto = Number(sh('docker', ['port', id, '80/tcp']).stdout.trim().split('\n')[0].split(':').pop());
    for (let i = 0; i < 40; i++) { // espera a que nginx conteste
      try { await pedir(puerto, 'GET', '/', {}); break; } catch { await new Promise((r) => setTimeout(r, 150)); }
    }
    const host = `127.0.0.1:${puerto}`;
    // sin Moonraker detrás, lo que pasa la guarda termina en 502
    assert.strictEqual(await pedir(puerto, 'POST', '/api/k2/x', { Host: host, Origin: `http://${host}` }), 502, 'Origin del mismo sitio');
    assert.strictEqual(await pedir(puerto, 'POST', '/api/k2/x', { Host: host, Origin: 'http://otro.ejemplo' }), 403, 'Origin ajeno');
    assert.strictEqual(await pedir(puerto, 'POST', '/api/k2/x', { Host: host, Origin: `http://${host}.otro.ejemplo` }), 403, 'Origin que solo empieza igual');
    assert.strictEqual(await pedir(puerto, 'POST', '/api/k2/x', { Host: host }), 403, 'sin Origin');
    assert.strictEqual(await pedir(puerto, 'PUT', '/api/k2/x', { Host: host, Origin: `http://${host}` }), 405, 'PUT');
    assert.strictEqual(await pedir(puerto, 'GET', '/api/k2/x', { Host: host }), 502, 'GET libre');
    assert.strictEqual(await pedir(puerto, 'POST', '/api/spoolman/x', { Host: host, Origin: `http://${host}` }), 405, 'spoolman es solo lectura');
  } finally {
    if (id) sh('docker', ['rm', '-f', id]);
    fs.rmSync(raiz, { recursive: true, force: true });
  }
});

test('/tiendas/api/vigilar: llega al servicio con el Host del navegador y sin caché', async (t) => {
  const motivo = motivoParaSaltar();
  if (motivo) return t.skip(motivo);
  // servicio falso en el host, en el puerto real del servicio (8093); el contenedor lo ve como host.docker.internal
  let visto = null;
  const falso = http.createServer((req, res) => {
    visto = { host: req.headers.host, ruta: req.url };
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end('{"reglas":[]}');
  });
  const error = await new Promise((ok) => {
    falso.once('error', ok);
    falso.listen(8093, '0.0.0.0', () => ok(null));
  });
  if (error) return t.skip(`el puerto 8093 está ocupado en esta máquina (${error.code})`);
  const raiz = instalarEnTmp();
  let id = '';
  try {
    const run = sh('docker', ['run', '-d', '-p', '127.0.0.1::80', ...argsContenedor(raiz), IMAGEN]);
    assert.strictEqual(run.status, 0, run.stderr);
    id = run.stdout.trim();
    const puerto = Number(sh('docker', ['port', id, '80/tcp']).stdout.trim().split('\n')[0].split(':').pop());
    for (let i = 0; i < 40; i++) {
      try { await pedir(puerto, 'GET', '/', {}); break; } catch { await new Promise((r) => setTimeout(r, 150)); }
    }
    const res = await new Promise((ok, mal) => {
      const req = http.request({ host: '127.0.0.1', port: puerto, method: 'POST', path: '/tiendas/api/vigilar',
        headers: { Host: 'mi-pi.local', Origin: 'http://mi-pi.local' } }, (r) => { r.resume(); r.on('end', () => ok(r)); });
      req.on('error', mal);
      req.end();
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(visto.host, 'mi-pi.local', 'el servicio tiene que ver el Host que mandó el navegador');
    assert.strictEqual(visto.ruta, '/tiendas/api/vigilar');
    assert.match(res.headers['cache-control'], /no-store/);
  } finally {
    if (id) sh('docker', ['rm', '-f', id]);
    fs.rmSync(raiz, { recursive: true, force: true });
    falso.close();
  }
});

test('/camara/: solo la foto y la lista de streams, con GET o HEAD; la API de administración de go2rtc no pasa', async (t) => {
  const motivo = motivoParaSaltar();
  if (motivo) return t.skip(motivo);
  const raiz = instalarEnTmp();
  let id = '';
  try {
    const run = sh('docker', ['run', '-d', '-p', '127.0.0.1::80', ...argsContenedor(raiz), IMAGEN]);
    assert.strictEqual(run.status, 0, run.stderr);
    id = run.stdout.trim();
    const puerto = Number(sh('docker', ['port', id, '80/tcp']).stdout.trim().split('\n')[0].split(':').pop());
    for (let i = 0; i < 40; i++) {
      try { await pedir(puerto, 'GET', '/', {}); break; } catch { await new Promise((r) => setTimeout(r, 150)); }
    }
    const h = { Host: `127.0.0.1:${puerto}` };
    // sin go2rtc detrás, lo que pasa la guarda termina en 502
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/frame.jpeg?src=k2', h), 502, 'la foto pasa');
    assert.strictEqual(await pedir(puerto, 'HEAD', '/camara/frame.jpeg?src=k2', h), 502, 'la foto con HEAD pasa');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/streams', h), 502, 'la lista de streams pasa');
    assert.strictEqual(await pedir(puerto, 'POST', '/camara/frame.jpeg', h), 403, 'POST a la foto');
    // R55: el query de la foto es solo src=<nombre simple>; nada de re-apuntar ni abrir streams nuevos.
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/frame.jpeg?src=k2&name=k2', h), 403, 'name= re-apunta el stream');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/frame.jpeg?name=k2', h), 403, 'name= solo');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/frame.jpeg?src=rtsp%3A%2F%2F198.51.100.9%2Fx', h), 403, 'src con URL');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/frame.jpeg?sr%63=rtsp%3A%2F%2Fx', h), 403, 'clave codificada');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/frame.jpeg?src=k2&src=otra', h), 403, 'src repetido');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/frame.jpeg?src=mi_camara-2', h), 502, 'un nombre simple pasa');
    assert.strictEqual(await pedir(puerto, 'POST', '/camara/config', h), 403, 'POST /camara/config');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/config', h), 403, 'GET /camara/config');
    assert.strictEqual(await pedir(puerto, 'POST', '/camara/restart', h), 403, 'POST /camara/restart');
    assert.strictEqual(await pedir(puerto, 'GET', '/camara/exec', h), 403, 'otra ruta');
  } finally {
    if (id) sh('docker', ['rm', '-f', id]);
    fs.rmSync(raiz, { recursive: true, force: true });
  }
});
